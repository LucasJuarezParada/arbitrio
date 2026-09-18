-- Arbitrio — esquema Postgres + pgvector
-- Idempotente: se puede ejecutar varias veces sin romper nada.
-- Ejecutar en el SQL Editor de Supabase o contra el Postgres local de docker-compose.

create extension if not exists vector;
create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------------
-- Tablas
-- ---------------------------------------------------------------------------

create table if not exists games (
    id         uuid primary key default gen_random_uuid(),
    slug       text unique not null,
    title      text not null,
    publisher  text,
    created_at timestamptz not null default now()
);

create table if not exists documents (
    id          uuid primary key default gen_random_uuid(),
    game_id     uuid not null references games (id) on delete cascade,
    filename    text not null,
    page_count  integer not null,
    -- SHA-256 del PDF: evita reingestar el mismo reglamento dos veces.
    checksum    text not null,
    created_at  timestamptz not null default now(),
    unique (game_id, checksum)
);

create table if not exists chunks (
    id          uuid primary key default gen_random_uuid(),
    document_id uuid not null references documents (id) on delete cascade,
    game_id     uuid not null references games (id) on delete cascade,
    ordinal     integer not null,
    content     text not null,
    -- Epígrafe del reglamento del que procede el fragmento ("Fase de comercio").
    section     text,
    page_start  integer not null,
    page_end    integer not null,
    embedding   vector(768),
    -- Columna generada: mantiene el índice léxico sincronizado sin código extra.
    fts         tsvector generated always as (to_tsvector('spanish', content)) stored,
    unique (document_id, ordinal)
);

-- ---------------------------------------------------------------------------
-- Índices
-- ---------------------------------------------------------------------------

-- HNSW sobre distancia coseno: búsqueda vectorial aproximada, O(log n).
create index if not exists chunks_embedding_idx
    on chunks using hnsw (embedding vector_cosine_ops);

-- GIN sobre el tsvector: búsqueda léxica exacta (nombres propios, números).
create index if not exists chunks_fts_idx
    on chunks using gin (fts);

create index if not exists chunks_game_id_idx on chunks (game_id);
create index if not exists documents_game_id_idx on documents (game_id);

-- ---------------------------------------------------------------------------
-- Consulta léxica
-- ---------------------------------------------------------------------------
-- Convierte la pregunta en una disyunción de sus lexemas: "fase | comerci | …".
--
-- Antes esto era `websearch_to_tsquery`, que une los términos con AND. Sobre una
-- pregunta en lenguaje natural —"¿Cuántos ciclos dura una partida de Puerto
-- Lunar?"— eso exige que las siete palabras aparezcan en el MISMO fragmento, y
-- casi nunca ocurre: el brazo léxico devolvía cero filas en la mayoría de las
-- preguntas y la búsqueda "híbrida" era vectorial pura sin que se notara.
-- La evaluación de `evaluation/` lo destapó midiendo cada brazo por separado.
--
-- Con OR, el trabajo de decidir cuánto vale cada coincidencia pasa a
-- `ts_rank_cd`, que es quien sabe hacerlo: pondera por frecuencia y por
-- proximidad entre los términos encontrados.
create or replace function lexical_query (query_text text)
returns tsquery
language sql
immutable
as $$
    -- quote_literal: un lexema puede traer apóstrofos o guiones que to_tsquery
    -- interpretaría como sintaxis de operador.
    --
    -- Una pregunta sin lexemas (solo signos, o solo palabras vacías) deja el
    -- string_agg en NULL y la función devuelve NULL. Es deliberado: `fts @@ null`
    -- no selecciona nada, que es justo lo que se quiere, y evita el `''::tsquery`
    -- que parecía la alternativa obvia — ese literal emite un NOTICE de
    -- "query doesn't contain lexemes" POR CADA FILA evaluada y llena el log del
    -- servidor en cada búsqueda.
    select to_tsquery('spanish', string_agg(quote_literal(lexeme), ' | '))
    from unnest(to_tsvector('spanish', query_text)) as t (lexeme, positions, weights);
$$;

-- ---------------------------------------------------------------------------
-- Búsqueda híbrida con Reciprocal Rank Fusion
-- ---------------------------------------------------------------------------
-- Dos recuperadores votan sobre el mismo corpus y se fusionan sus rankings:
--
--   * semántico (pgvector): entiende paráfrasis — "¿cuándo acaba la partida?"
--     encuentra "fin del juego" aunque no compartan ni una palabra.
--   * léxico (tsvector): acierta en lo que el embedding difumina — nombres de
--     cartas, cifras exactas, terminología propia del juego.
--
-- RRF los combina por POSICIÓN, no por puntuación: score = Σ w_i/(k + rank_i).
-- Es lo que permite mezclar una distancia coseno con un ts_rank sin tener que
-- normalizar dos escalas que no son comparables entre sí.
--
-- Los pesos existen para poder apagar un brazo entero y medirlo solo: con
-- w_lexical = 0 esto es búsqueda vectorial pura, y con w_semantic = 0 es BM25
-- del pobre. Es lo que consume `eval/` para comparar las tres configuraciones
-- sobre el mismo corpus, que es la única forma de justificar con números que el
-- híbrido merece la complejidad que añade.

-- La firma cambió al añadir los pesos. Sin este drop, Postgres se queda con las
-- dos versiones como sobrecargas y una llamada de 5 argumentos sigue cayendo en
-- la antigua, que ignora los pesos en silencio.
drop function if exists match_chunks (vector, text, uuid, integer, integer, integer);

create or replace function match_chunks (
    query_embedding vector(768),
    query_text      text,
    filter_game_id  uuid    default null,
    match_count     integer default 8,
    -- Profundidad de cada ranking antes de fusionar. Más ancho = más recall.
    candidate_count integer default 40,
    -- Constante de amortiguación de RRF. 60 es el valor del paper original
    -- (Cormack et al., 2009); suaviza el peso de los primeros puestos.
    rrf_k           integer default 60,
    -- Peso de cada recuperador. 0 lo desactiva por completo: el brazo no
    -- aporta candidatos, no solo puntuación.
    w_semantic      double precision default 1.0,
    w_lexical       double precision default 1.0
)
returns table (
    id         uuid,
    content    text,
    section    text,
    page_start integer,
    page_end   integer,
    game_id    uuid,
    game_title text,
    filename   text,
    score      double precision
)
language sql
stable
as $$
    with semantic as (
        select c.id,
               row_number() over (order by c.embedding <=> query_embedding) as rank
        from chunks c
        where c.embedding is not null
          and w_semantic > 0
          and (filter_game_id is null or c.game_id = filter_game_id)
        order by c.embedding <=> query_embedding
        limit candidate_count
    ),
    lexical as (
        select c.id,
               row_number() over (
                   order by ts_rank_cd(c.fts, lexical_query(query_text)) desc
               ) as rank
        from chunks c
        where c.fts @@ lexical_query(query_text)
          and w_lexical > 0
          and (filter_game_id is null or c.game_id = filter_game_id)
        order by ts_rank_cd(c.fts, lexical_query(query_text)) desc
        limit candidate_count
    )
    select c.id,
           c.content,
           c.section,
           c.page_start,
           c.page_end,
           c.game_id,
           g.title as game_title,
           d.filename,
           -- full join: un fragmento puede aparecer en un ranking y no en el otro.
           coalesce(w_semantic / (rrf_k + s.rank), 0.0)
         + coalesce(w_lexical  / (rrf_k + l.rank), 0.0) as score
    from semantic s
    full join lexical l on l.id = s.id
    join chunks c    on c.id = coalesce(s.id, l.id)
    join games g     on g.id = c.game_id
    join documents d on d.id = c.document_id
    order by score desc
    limit match_count;
$$;
