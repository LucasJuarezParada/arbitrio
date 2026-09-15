"""Punto de entrada de la API de Meeple RAG."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import get_settings
from app.core.gemini import GeminiClient, GeminiError
from app.core.ratelimit import RateLimiter
from app.db.pool import apply_schema, create_pool

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("meeple")

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    # El esquema se aplica con una conexion suelta y ANTES de abrir el pool:
    # el pool registra el tipo `vector` al conectar, y ese tipo no existe hasta
    # que `create extension vector` se ha ejecutado.
    await apply_schema(settings)
    logger.info("Esquema aplicado")

    pool = create_pool(settings)
    await pool.open(wait=True, timeout=15)
    app.state.pool = pool

    try:
        app.state.gemini = GeminiClient(settings)
    except GeminiError as exc:
        # Se arranca igualmente: /health y /api/games siguen siendo útiles y el
        # mensaje de error es mucho más claro que un fallo al importar.
        logger.warning("Gemini no disponible: %s", exc)
        app.state.gemini = None

    # Vive en app.state y no como global del módulo: así los tests pueden
    # montar la aplicación sin heredar las cuentas de otra instancia.
    app.state.rate_limiter = (
        RateLimiter(settings.rate_limit_requests, settings.rate_limit_window_seconds)
        if settings.rate_limit_requests > 0
        else None
    )
    if app.state.rate_limiter is None:
        logger.info("Limitador de consultas desactivado")
    else:
        logger.info(
            "Tope de consultas: %d cada %gs por cliente",
            settings.rate_limit_requests,
            settings.rate_limit_window_seconds,
        )

    logger.info(
        "Listo — generación: %s | embeddings: %s (%d dims)",
        settings.generation_model,
        settings.embedding_model,
        settings.embedding_dimensions,
    )
    yield
    await pool.close()


app = FastAPI(
    title="Meeple RAG",
    description=(
        "API de preguntas y respuestas sobre reglamentos de juegos de mesa. "
        "Recuperación híbrida (pgvector + búsqueda léxica, fusionadas con RRF) "
        "y respuestas citadas página a página."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    # La autenticación viaja en una cabecera propia, nunca en cookies: permitir
    # credenciales solo ampliaría la superficie sin que nada lo use.
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


# ---------------------------------------------------------------------------
# Frontend
# ---------------------------------------------------------------------------
# En producción la imagen trae el build de Vite en backend/static y la API lo
# sirve ella misma: un solo origen, así que las rutas relativas /api del
# frontend funcionan igual que detrás del proxy de Vite en desarrollo, y no
# hace falta CORS ni una variable con la URL de la API.
#
# En local ese directorio no existe y no se monta nada: el front sigue
# sirviéndose desde `npm run dev`.
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

if STATIC_DIR.is_dir():
    # Se monta despues de include_router: Starlette recorre las rutas en orden
    # de registro y la primera que encaja gana, asi que /api y /docs mandan
    # sobre este comodin. html=True es lo que hace que "/" sirva index.html.
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")
    logger.info("Sirviendo el frontend desde %s", STATIC_DIR)
else:
    # Sin build (desarrollo local) la raiz no puede servir la web, asi que al
    # menos apunta a la documentacion. Va en el else y no suelto: una ruta "/"
    # registrada antes del mount se impondria a el y taparia el index.html.
    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {"servicio": "meeple-rag", "docs": "/docs"}
