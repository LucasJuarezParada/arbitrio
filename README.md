# Meeple RAG

Aplicación web para resolver dudas de reglas de juegos de mesa. Subes el PDF de un
reglamento y preguntas en lenguaje natural; la respuesta sale **únicamente** del texto
del PDF y cita la página exacta de la que procede cada afirmación.

```
┌──────────┐   PDF    ┌───────────────────────────┐  vectores  ┌──────────────┐
│ Reglamento│ ───────▶│ extracción → troceado →    │ ─────────▶ │  Postgres    │
│   (PDF)   │         │ embeddings (Gemini)        │            │  + pgvector  │
└──────────┘          └───────────────────────────┘            └──────┬───────┘
                                                                      │
┌──────────┐ pregunta ┌───────────────────────────┐   híbrida         │
│  Jugador │ ───────▶ │ búsqueda vectorial + léxica│ ◀────────────────┘
└──────────┘          │ fusionadas con RRF         │
      ▲               └─────────────┬─────────────┘
      │  respuesta                  │ fragmentos
      │  citada (SSE)   ┌───────────▼─────────────┐
      └──────────────── │ Gemini con los fragmentos│
                        │ como único contexto      │
                        └─────────────────────────┘
```

## Por qué está construido así

**Búsqueda híbrida en vez de solo vectorial.** Un reglamento mezcla dos tipos de
consulta: las parafraseadas ("¿cuándo se acaba la partida?" contra un epígrafe
titulado "Fin del juego") y las literales (el nombre exacto de una carta, una cifra,
un término propio del juego). La búsqueda vectorial resuelve bien la primera y se
difumina en la segunda; la búsqueda léxica hace justo lo contrario. Aquí corren las
dos y sus rankings se fusionan con **Reciprocal Rank Fusion**, que combina por
posición en lugar de por puntuación — lo que permite mezclar una distancia coseno con
un `ts_rank` sin tener que normalizar dos escalas que no son comparables. Todo ocurre
dentro de Postgres, en la función `match_chunks` de
[`schema.sql`](backend/app/db/schema.sql).

**Citas a nivel de página.** Cada fragmento guarda el rango de páginas y el epígrafe
del que salió. El modelo tiene orden de citar `[1]`, `[2]`… y la interfaz convierte
esas marcas en chips pinchables que resaltan el fragmento original. Una respuesta que
no se puede verificar no sirve para resolver una discusión en mitad de una partida.

**Se prefiere decir "no lo sé".** Si la búsqueda no devuelve nada, ni siquiera se
llama al modelo: se responde que el reglamento no lo cubre. Llamar al LLM sin contexto
solo consigue que responda de memoria, que es exactamente lo que un árbitro de reglas
no debe hacer.

**El troceado respeta la estructura del reglamento.** `pypdf` emite un salto de línea
por cada línea impresa, sin distinguir el corte a mitad de frase del final de párrafo.
[`text.py`](backend/app/core/text.py) reconstruye esa diferencia antes de trocear; sin
ese paso los epígrafes quedan fundidos con el párrafo siguiente y los fragmentos se
parten por el ancho de columna del PDF en vez de por su significado.

## Stack

| Capa | Tecnología |
|------|-----------|
| API | FastAPI · Python 3.12 · psycopg 3 (async) |
| Base de datos | PostgreSQL 17 + pgvector (HNSW) + `tsvector` |
| Embeddings | Gemini `gemini-embedding-2`, 768 dims, normalizados |
| Generación | Gemini `gemini-3.8-flash`, respuesta en streaming (SSE) |
| Frontend | React 19 · TypeScript estricto · Vite 6 · sin librería de UI |

## Puesta en marcha

Necesitas Python 3.12+, Node 20+, Docker y una clave de
[Google AI Studio](https://aistudio.google.com/apikey) (tiene nivel gratuito).

```bash
# 1. Base de datos
docker compose up -d

# 2. Backend
cd backend
cp .env.example .env          # y pon tu GEMINI_API_KEY dentro
uv venv && uv pip install -e ".[dev]"
python run.py                 # http://127.0.0.1:8000/docs

# 3. Frontend (en otra terminal)
cd frontend
npm install
npm run dev                   # http://localhost:5173
```

El esquema se aplica solo al arrancar la API: `schema.sql` es idempotente y se ejecuta
contra una conexión suelta antes de abrir el pool.

### Corpus de ejemplo

El repositorio no incluye reglamentos reales, por licencia. Trae un generador de un
reglamento ficticio ("Puerto Lunar") para poder probar sin depender de nada externo:

```bash
cd backend
./scripts/seed.sh
```

## Despliegue con Supabase

Supabase es Postgres, así que el único cambio es `DATABASE_URL`:

1. Crea un proyecto y copia la cadena del *Session pooler*
   (*Project Settings → Database → Connection string*).
2. Pégala en `DATABASE_URL`.
3. Arranca la API: aplica el esquema y crea la extensión `vector` por su cuenta.

## Detalles de implementación que conviene saber

**La API de embeddings acepta un texto por petición.** Si se le manda una lista
devuelve un único vector, sin error ni aviso — un fallo silencioso que corrompe el
índice emparejando fragmentos con vectores ajenos. Por eso cada fragmento va en su
propia llamada, con concurrencia acotada por semáforo en lugar de lotes.
Ver [`gemini.py`](backend/app/core/gemini.py).

**Los embeddings se renormalizan.** Al pedir menos dimensiones de las nativas, Gemini
trunca el vector (Matryoshka) y deja de devolverlo con norma 1, lo que degrada la
distancia coseno de forma silenciosa.

**Los tipos van marcados en la llamada a `match_chunks`.** Postgres resuelve qué
función invocar por la firma exacta: sin `::vector` y `::int` explícitos, el embedding
llega como `double precision[]` y no encuentra ninguna sobrecarga que encaje.

**En Windows hace falta `run.py`.** psycopg en modo async no funciona sobre el
`ProactorEventLoop`, y uvicorn no elige el bucle por la política global de asyncio sino
pasando un `loop_factory` explícito — así que `set_event_loop_policy` no sirve de nada
y hay que construir el bucle a mano. En Linux y macOS `run.py` equivale a lanzar
`uvicorn app.main:app`.

## API

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/health` | Estado de la API y de la base de datos |
| `GET` | `/api/games` | Juegos del corpus con sus recuentos |
| `POST` | `/api/games/documents` | Ingesta un reglamento (multipart: `file`, `title`, `publisher`) |
| `DELETE` | `/api/games/{slug}` | Borra un juego y, en cascada, sus fragmentos |
| `POST` | `/api/ask` | Pregunta; devuelve respuesta y citas de una vez |
| `POST` | `/api/ask/stream` | Igual, en streaming SSE (`sources` → `token`… → `done`) |

Documentación interactiva en `/docs`.

## Tests

```bash
cd backend
.venv/Scripts/python -m pytest    # Linux/macOS: .venv/bin/python
.venv/Scripts/python -m ruff check app/ tests/
```

Los tests cubren la reconstrucción del texto, el troceado, el formateo de citas y la
normalización de vectores — la parte determinista, que es donde se decide la calidad
de la recuperación. Las llamadas a Gemini y a Postgres se validan a mano contra los
servicios reales, no con mocks que solo confirmarían lo que ya damos por supuesto.

## Limitaciones conocidas

- **Solo PDFs con texto.** Un reglamento escaneado necesita pasar antes por OCR.
- **Índice léxico en español.** La columna `fts` usa `to_tsvector('spanish', …)`.
  Para un corpus en inglés hay que cambiar la configuración y reindexar.
- **Sin historial de conversación.** Cada pregunta se resuelve por separado; no hay
  seguimiento del tipo "¿y si son cuatro jugadores?".
- **Sin autenticación.** Cualquiera que llegue a la instancia puede subir y borrar
  reglamentos.
