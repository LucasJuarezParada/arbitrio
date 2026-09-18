# Arbitrio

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

Ese párrafo era, hasta hace poco, una declaración de intenciones sin comprobar. Ahora
hay un banco de evaluación que la mide: el híbrido saca **MRR 0.757** frente a 0.594
del vectorial solo y 0.720 del léxico solo, y la ventaja se concentra justo donde
debe — en las preguntas cuya respuesta es distinta en cada juego. Los números y cómo
reproducirlos están en [Evaluación de la recuperación](#evaluación-de-la-recuperación).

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
| Generación | Gemini `gemini-3.8-flash` en local, `gemini-3.5-flash-lite` en el despliegue, respuesta en streaming (SSE) |
| Frontend | React 19 · TypeScript estricto · Vite 6 · sin librería de UI |
| Evaluación | Conjunto dorado propio · Hit@k, Recall@k, MRR, nDCG@k · sin dependencias |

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

El repositorio no incluye reglamentos reales, por licencia. Trae en su lugar cuatro
reglamentos ficticios en [`scripts/corpus/`](backend/scripts/corpus/) — Puerto Lunar,
Raíz de Invierno, El Último Tranvía y Cofradía del Yunque — que se generan a PDF y se
ingestan de una vez:

```bash
cd backend
./scripts/seed.sh          # genera los PDFs y los sube a la API local
```

No son cuatro juegos porque cuatro luzca más que uno. Están escritos para **pisarse
entre sí**: los cuatro tienen fases con el mismo nombre, límites de mano con la misma
cifra y recursos homónimos, pero resueltos de forma distinta y a veces contradictoria.
La ficha de Primer Jugador pasa a la izquierda en Puerto Lunar y a la derecha en Raíz
de Invierno; el Cristal vale 2 puntos en Puerto Lunar y ninguno en Cofradía del Yunque;
en Puerto Lunar se comercia libremente entre jugadores y en Cofradía está prohibido.

Con un solo reglamento de seis fragmentos, cualquier recuperador acierta por descarte y
no hay nada que medir. Con cuatro que se contradicen, la pregunta "¿puedo cambiar
recursos con otro jugador?" tiene dos respuestas opuestas en el corpus y recuperar la
del juego equivocado es un fallo de verdad. Eso es lo que hace que la evaluación diga
algo.

## Despliegue

Se despliega como **un solo servicio**: el [`Dockerfile`](Dockerfile) compila el
frontend y la API sirve el resultado. Como ambos comparten origen, las rutas
relativas `/api/…` del frontend siguen funcionando igual que detrás del proxy de
Vite, y no hacen falta ni `CORS_ORIGINS` ni una variable con la URL del backend.

La base de datos va aparte, en Supabase: el Postgres del plan gratuito de Render
no trae pgvector.

### 1. Base de datos

Crea un proyecto en [Supabase](https://supabase.com) y copia la cadena del
*Session pooler* (*Project Settings → Database → Connection string*). Tiene que
ser **el pooler**, no la conexión directa: esta última solo escucha por IPv6 y
Render no tiene salida IPv6.

No hay que ejecutar nada más: la API aplica `schema.sql` al arrancar y crea la
extensión `vector` por su cuenta.

### 2. Servicio

El repositorio trae un [`render.yaml`](render.yaml), así que en Render basta con
*New → Blueprint* y apuntar al repositorio. Quedan tres variables:

| Variable | Valor |
|----------|-------|
| `DATABASE_URL` | La cadena del pooler de Supabase |
| `GEMINI_API_KEY` | La clave de Google AI Studio |
| `ADMIN_TOKEN` | Lo genera Render; se consulta en *Environment* |

El blueprint fija además `GENERATION_MODEL=gemini-3.5-flash-lite`, y no por
ahorrar: el nivel gratuito de `gemini-3.8-flash` se agota en **20 generaciones al
día por proyecto**, y esa cuota es *por modelo*, así que flash-lite llega con
presupuesto propio. La pérdida de calidad es pequeña porque el modelo no razona
sobre las reglas — reformula y cita fragmentos que ya le llegan dados.

Conviene que el proyecto de Supabase esté en la misma región que el servicio
(`frankfurt` en el blueprint) para no pagar un salto transatlántico por consulta.

El plan gratuito duerme el servicio tras 15 minutos sin tráfico: la primera
visita después de un rato tarda unos 50 segundos en despertarlo.

### 3. Corpus

Con `ADMIN_TOKEN` configurado la instancia es de **solo lectura**: se consulta,
pero no se sube ni se borra. Para cargar reglamentos, abre la web, despliega
*Tengo la llave de administrador* en el panel izquierdo y pega el token; queda
en `localStorage` y el formulario de subida aparece. También sirve `curl`:

```bash
curl -X POST https://TU-SERVICIO.onrender.com/api/games/documents \
  -H "X-Admin-Token: TU_TOKEN" \
  -F file=@reglamento.pdf \
  -F title="Puerto Lunar"
```

Sin `ADMIN_TOKEN` en el entorno la guardia se desactiva entera, que es lo que
hace cómodo el desarrollo local.

### Qué cambia al quedar expuesto

Publicar una instancia introduce dos problemas que no existen en local, y el
código los trata de forma distinta:

**Las escrituras se cierran con llave.** `ADMIN_TOKEN` protege ingesta y
borrado. Es una llave compartida, no un sistema de cuentas, pero es la
diferencia entre un corpus estable y uno que cualquiera puede vaciar.

**Las consultas no se pueden cerrar — son el producto — así que se limitan.**
Cada pregunta gasta una llamada de embedding y otra de generación contra una
cuota ajena, y un bucle de `curl` la agota para todos los visitantes. Hay un
tope por cliente (`RATE_LIMIT_REQUESTS` cada `RATE_LIMIT_WINDOW_SECONDS`, 15
por minuto de serie) en
[`ratelimit.py`](backend/app/core/ratelimit.py). Es una ventana deslizante en
memoria, válida porque el despliegue es de una sola instancia: con varias
réplicas cada una llevaría su cuenta y el tope real se multiplicaría.

El cliente se identifica por la primera entrada de `X-Forwarded-For`, porque
detrás del proxy de Render `request.client.host` es la dirección del propio
proxy e igual para todo el mundo. Esa cabecera es falsificable, así que el tope
acota el uso perezoso o accidental, no a un atacante decidido.

**Los errores de los servicios externos no se reenvían tal cual.** El texto de
un error de Gemini trae su propio volcado —cuotas, modelos, enlaces internos—;
va al log del servidor y al cliente le llega una frase.

### Probar la imagen antes de desplegar

```bash
docker compose up -d                      # Postgres local
docker build -t arbitrio:local .
docker run --rm -p 8000:8000 \
  -e DATABASE_URL="postgresql://arbitrio:arbitrio@host.docker.internal:5433/arbitrio" \
  -e GEMINI_API_KEY="..." \
  -e ADMIN_TOKEN="pruebas" \
  arbitrio:local
```

La aplicación entera queda en `http://localhost:8000`.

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
| `GET` | `/api/config` | Si la instancia protege las escrituras |
| `GET` | `/api/games` | Juegos del corpus con sus recuentos |
| `POST` | `/api/games/documents` | 🔒 Ingesta un reglamento (multipart: `file`, `title`, `publisher`) |
| `DELETE` | `/api/games/{slug}` | 🔒 Borra un juego y, en cascada, sus fragmentos |
| `POST` | `/api/ask` | Pregunta; devuelve respuesta y citas de una vez |
| `POST` | `/api/ask/stream` | Igual, en streaming SSE (`sources` → `token`… → `done`) |

🔒 Exige la cabecera `X-Admin-Token` cuando la variable `ADMIN_TOKEN` está
definida. Sin ella, abiertos.

Documentación interactiva en `/docs`.

## Evaluación de la recuperación

Un RAG no se puede juzgar leyendo dos respuestas y concluyendo que "va bien". El
paquete [`evaluation/`](backend/evaluation/) mide la parte que sí es medible —qué
fragmentos recupera la búsqueda y en qué orden— contra 35 preguntas anotadas a mano
sobre el corpus de ejemplo.

```bash
cd backend
python -m evaluation            # compara vectorial, léxico e híbrido
python -m evaluation --sweep    # barre además rrf_k y los pesos
python -m evaluation --fallos   # lista lo que el híbrido no resuelve
```

### Cómo está anotado

Cada pregunta guarda fragmentos de texto **literales** del reglamento que la responde.
Un fragmento recuperado cuenta como acierto si contiene alguno de esos textos y además
pertenece al juego correcto. Anotar por texto y no por identificador de fragmento es lo
que permite volver a trocear el corpus o cambiar el tamaño objetivo sin reetiquetar
nada. Las preguntas se lanzan **sin filtro de juego**: el recuperador tiene que deducir
de qué juego se habla, que es justo donde el corpus está diseñado para hacer daño.

Las preguntas se agrupan en cuatro familias, porque el promedio global esconde lo
interesante: `parafrasis` (la respuesta no comparte vocabulario con la pregunta),
`literal` (nombres propios), `numerica` (cifras exactas) y `colision` (la misma regla
existe en varios juegos con respuestas distintas).

### Resultados

23 fragmentos, 4 juegos, 35 preguntas. `Hit@k` es el porcentaje de preguntas con algún
acierto en los primeros k; `MRR`, la media de 1/posición del primer acierto.

| Recuperador | Hit@1 | Hit@3 | Hit@5 | Recall@5 | MRR | nDCG@5 |
| --- | --- | --- | --- | --- | --- | --- |
| vectorial (solo pgvector) | 31% | 83% | 100% | 99% | 0.594 | 0.694 |
| léxico (solo `tsvector`) | 57% | 89% | 97% | 90% | 0.720 | 0.746 |
| **híbrido (lo que sirve la API)** | **60%** | **97%** | 97% | 96% | **0.757** | **0.800** |

MRR por familia:

| Familia | n | vectorial | léxico | híbrido |
| --- | --- | --- | --- | --- |
| parafrasis | 6 | 0.514 | 0.639 | 0.556 |
| literal | 4 | 0.675 | 1.000 | 0.875 |
| numerica | 10 | 0.558 | 0.742 | 0.717 |
| colision | 15 | 0.628 | 0.663 | **0.833** |

El desglose es más honesto que el total. El léxico gana por su cuenta en `literal` y
`numerica` — lógico, ahí la respuesta contiene la palabra exacta de la pregunta. Donde
la fusión aporta algo que ningún brazo tiene por separado es en `colision`, la familia
más grande y la única difícil: 0.833 frente a 0.663 y 0.628. Ese es el argumento
entero a favor del híbrido, y no se ve en la media.

### Lo que encontró la evaluación

**La búsqueda híbrida no era híbrida.** La primera ejecución dio MRR 0.086 al brazo
léxico y columnas idénticas dígito a dígito para "vectorial" e "híbrido". La causa:
`websearch_to_tsquery` une los términos con AND, así que una pregunta en lenguaje
natural exigía que sus siete palabras aparecieran en el mismo fragmento. Casi nunca
ocurría, el brazo léxico devolvía cero filas y la fusión era vectorial pura sin que
nada lo delatara. Sustituirlo por una disyunción de lexemas (`lexical_query` en
`schema.sql`) subió ese brazo de **0.086 a 0.720**.

**El peso de los brazos importa más que `rrf_k`.** Barrer la constante de
amortiguación entre 5 y 120 no mueve ni un decimal sobre este corpus. Barrer los pesos
sí: a 2:1 a favor del léxico, el híbrido pasa de 0.698 a 0.757 y mejora en tres de las
cuatro familias. Esa proporción vive en `config.py` (`retrieval_weight_*`), no clavada
en el SQL, para poder revisarla contra un corpus real.

**Queda un fallo, y es el que tenía que quedar.** La única pregunta que el híbrido no
resuelve en los cinco primeros puestos es "¿cuándo se acaba una partida de Cofradía del
Yunque?", cuya respuesta está escrita como "la Cofradía cierra sus puertas" — sin una
sola palabra en común con la pregunta. Está puesta a propósito para marcar el límite.

### Qué NO mide esto

Mide **recuperación**, no calidad de la respuesta generada: no hay nada aquí sobre si
el modelo alucina, cita mal o reformula de forma engañosa. Eso exige otro montaje, con
juez y presupuesto de generación, y el techo de cuota del nivel gratuito de Gemini lo
hace poco práctico en este proyecto.

Y los números salen de un corpus sintético de 23 fragmentos con preguntas escritas por
la misma persona que escribió los reglamentos. Sirven para comparar configuraciones
entre sí sobre igual terreno, que es para lo que están; no son una estimación de cómo
se comportaría contra mil reglamentos reales.

## Tests

```bash
cd backend
.venv/Scripts/python -m pytest    # Linux/macOS: .venv/bin/python
.venv/Scripts/python -m ruff check app/ tests/ evaluation/ scripts/
```

Los tests cubren la reconstrucción del texto, el troceado, el formateo de citas, la
normalización de vectores y las métricas de recuperación — la parte determinista, que
es donde se decide la calidad de la recuperación. Las llamadas a Gemini y a Postgres se
validan a mano contra los servicios reales, no con mocks que solo confirmarían lo que
ya damos por supuesto.

`test_dataset.py` comprueba que cada texto anotado siga apareciendo literalmente en su
reglamento y **solo** en él. Es la salvaguarda contra el fallo silencioso más probable
de todo esto: retocar una frase de un reglamento y dejar huérfana una anotación, con lo
que la evaluación pasaría a medir otra cosa sin avisar.

## Limitaciones conocidas

- **Solo PDFs con texto.** Un reglamento escaneado necesita pasar antes por OCR.
- **Índice léxico en español.** La columna `fts` usa `to_tsvector('spanish', …)`.
  Para un corpus en inglés hay que cambiar la configuración y reindexar.
- **Sin historial de conversación.** Cada pregunta se resuelve por separado; no hay
  seguimiento del tipo "¿y si son cuatro jugadores?".
- **La evaluación mide recuperación, no generación.** Hay números para saber si la
  búsqueda encuentra el fragmento correcto, y ninguno para saber si el modelo lo usa
  bien. Medir alucinación o fidelidad de la cita exige un juez y presupuesto de
  generación que el nivel gratuito de Gemini no da.
- **El conjunto de evaluación es sintético y pequeño.** 23 fragmentos y 35 preguntas
  escritas por la misma persona que escribió los reglamentos. Vale para comparar
  configuraciones entre sí; no para estimar el comportamiento sobre reglamentos
  reales, ni para afinar pesos hasta el tercer decimal.
- **Sin usuarios.** `ADMIN_TOKEN` es una llave única compartida, no un sistema de
  cuentas: basta para que una instancia pública no sea escribible por cualquiera,
  pero no distingue quién sube qué ni permite corpus separados por persona.
- **El techo real lo pone la cuota de Gemini.** El nivel gratuito de
  `gemini-3.8-flash` permite 5 generaciones por minuto y **20 al día** en todo el
  proyecto, no por visitante. Una instancia pública agota la cuota del día con las
  primeras veinte preguntas y a partir de ahí solo devuelve el aviso de servicio no
  disponible, por holgado que sea el tope por cliente. Para que una demo aguante
  hay que activar facturación en la API o bajar a un modelo con cuota gratuita más
  amplia. El despliegue de este repositorio hace lo segundo.
