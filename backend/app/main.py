"""Punto de entrada de la API de Meeple RAG."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import get_settings
from app.core.gemini import GeminiClient, GeminiError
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
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {"servicio": "meeple-rag", "docs": "/docs"}
