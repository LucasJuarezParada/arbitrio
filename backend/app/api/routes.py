"""Endpoints HTTP de la API."""

import json
import logging
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse

from app.api.deps import GeminiDep, PoolDep, SettingsDep
from app.api.security import AdminDep, RateLimitDep
from app.core import rag
from app.core.chunking import chunk_pages
from app.core.gemini import GeminiError
from app.core.pdf import PdfExtractionError, checksum, extract_pages
from app.core.slug import slugify
from app.db import repository
from app.db.pool import transaction
from app.models.schemas import AskIn, AskOut, GameOut, IngestOut

logger = logging.getLogger("arbitrio.api")

router = APIRouter(prefix="/api")

# Los fallos de los servicios externos se registran enteros en el servidor y
# hacia el cliente sale una frase. El texto de un GeminiError trae el volcado
# del error del proveedor —cuotas, modelos, enlaces internos—, que no le
# corresponde a un visitante anónimo y además no le dice nada útil.
ERROR_GENERACION = (
    "El servicio de respuestas no está disponible ahora mismo. "
    "Inténtalo de nuevo en unos segundos."
)
ERROR_EMBEDDING = "No se ha podido indexar el reglamento: el servicio de embeddings ha fallado."
ERROR_CONSULTA = "No se ha podido preparar la búsqueda. Inténtalo de nuevo en unos segundos."


@router.get("/health", tags=["sistema"])
async def health(pool: PoolDep) -> dict[str, str]:
    """Comprueba que la API y la base de datos responden."""
    try:
        async with pool.connection() as conn:
            await conn.execute("select 1;")
    except Exception as exc:  # noqa: BLE001
        # El str() de una excepcion de psycopg lleva host, puerto y usuario de
        # la base de datos: reconocimiento gratis para quien sondee el endpoint,
        # que ademas es publico porque Render lo usa como healthcheck.
        logger.exception("Healthcheck fallido")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Base de datos inaccesible."
        ) from exc
    return {"status": "ok"}


@router.get("/config", tags=["sistema"])
async def config(settings: SettingsDep) -> dict[str, bool]:
    """Ajustes que la interfaz necesita conocer antes de pintarse.

    Hoy solo si la instancia protege las escrituras: con eso el frontend sabe
    si ofrecer el formulario de subida o presentarse como una demo de solo
    lectura, en vez de dejar al visitante toparse con un 401.
    """
    return {"writes_protected": settings.writes_protected}


@router.get("/games", response_model=list[GameOut], tags=["juegos"])
async def get_games(pool: PoolDep) -> list[GameOut]:
    """Lista los juegos del corpus con su número de reglamentos y fragmentos."""
    return [GameOut(**row) for row in await repository.list_games(pool)]


@router.post(
    "/games/documents",
    response_model=IngestOut,
    status_code=status.HTTP_201_CREATED,
    tags=["juegos"],
    dependencies=[AdminDep],
)
async def ingest_rulebook(
    pool: PoolDep,
    gemini: GeminiDep,
    settings: SettingsDep,
    file: UploadFile = File(description="Reglamento en PDF"),
    title: str = Form(description="Nombre del juego"),
    publisher: str | None = Form(default=None),
) -> IngestOut:
    """Ingesta un reglamento: extrae, trocea, embebe y almacena."""
    data = await _read_upload(file, settings.max_upload_mb)
    digest = checksum(data)

    try:
        pages = extract_pages(data)
    except PdfExtractionError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    chunks = chunk_pages(
        pages,
        target_chars=settings.chunk_target_chars,
        overlap_chars=settings.chunk_overlap_chars,
    )
    if not chunks:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "El PDF no produjo ningún fragmento aprovechable.",
        )

    slug = slugify(title)
    async with transaction(pool) as conn:
        game_id = await repository.get_or_create_game(conn, slug, title.strip(), publisher)
        existing = await repository.find_document(conn, game_id, digest)
        if existing:
            # Mismo fichero ya ingestado: no re-embebemos (cuesta cuota).
            return IngestOut(
                game_id=game_id,
                game_slug=slug,
                document_id=existing["id"],
                filename=existing["filename"],
                pages=len(pages),
                chunks=0,
                already_ingested=True,
            )

    try:
        embeddings = await gemini.embed_documents([c.content for c in chunks])
    except GeminiError as exc:
        logger.error("Indexación de '%s' fallida: %s", slug, exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, ERROR_EMBEDDING) from exc

    async with transaction(pool) as conn:
        document_id = await repository.insert_document(
            conn, game_id, file.filename or "reglamento.pdf", len(pages), digest
        )
        stored = await repository.insert_chunks(conn, document_id, game_id, chunks, embeddings)

    return IngestOut(
        game_id=game_id,
        game_slug=slug,
        document_id=document_id,
        filename=file.filename or "reglamento.pdf",
        pages=len(pages),
        chunks=stored,
    )


@router.delete(
    "/games/{slug}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["juegos"],
    dependencies=[AdminDep],
)
async def remove_game(slug: str, pool: PoolDep) -> None:
    if not await repository.delete_game(pool, slug):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No existe el juego '{slug}'.")


@router.post(
    "/ask", response_model=AskOut, tags=["consultas"], dependencies=[RateLimitDep]
)
async def ask(payload: AskIn, pool: PoolDep, gemini: GeminiDep, settings: SettingsDep) -> AskOut:
    """Responde una duda de reglas y devuelve respuesta y citas de una vez."""
    rows = await _retrieve(payload, pool, gemini, settings)
    try:
        parts = [token async for token in rag.stream_answer(gemini, payload.question, rows)]
    except GeminiError as exc:
        logger.error("Generación fallida: %s", exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, ERROR_GENERACION) from exc
    return AskOut(answer="".join(parts), sources=rag.to_sources(rows))


@router.post("/ask/stream", tags=["consultas"], dependencies=[RateLimitDep])
async def ask_stream(
    payload: AskIn, pool: PoolDep, gemini: GeminiDep, settings: SettingsDep
) -> StreamingResponse:
    """Igual que /ask pero en streaming SSE.

    Las citas se envían en el primer evento, antes del primer token: así la
    interfaz puede mostrar de dónde va a salir la respuesta mientras esta
    todavía se está escribiendo.
    """
    rows = await _retrieve(payload, pool, gemini, settings)

    async def events() -> AsyncIterator[str]:
        sources = [s.model_dump() for s in rag.to_sources(rows)]
        yield _sse("sources", {"sources": sources})
        try:
            async for token in rag.stream_answer(gemini, payload.question, rows):
                yield _sse("token", {"text": token})
        except GeminiError as exc:
            logger.error("Generación en streaming fallida: %s", exc)
            yield _sse("error", {"message": ERROR_GENERACION})
        yield _sse("done", {})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _read_upload(file: UploadFile, max_mb: int) -> bytes:
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Solo se aceptan ficheros PDF."
        )
    data = await file.read()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "El fichero está vacío.")
    if len(data) > max_mb * 1024 * 1024:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"El PDF supera el límite de {max_mb} MB.",
        )
    return data


async def _retrieve(payload: AskIn, pool: PoolDep, gemini: GeminiDep, settings: SettingsDep):
    """Resuelve el filtro de juego y ejecuta la búsqueda híbrida."""
    game_id: UUID | None = None
    if payload.game_slug:
        games = {g["slug"]: g["id"] for g in await repository.list_games(pool)}
        if payload.game_slug not in games:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, f"No existe el juego '{payload.game_slug}'."
            )
        game_id = games[payload.game_slug]

    try:
        embedding = await gemini.embed_query(payload.question)
    except GeminiError as exc:
        logger.error("Embedding de la consulta fallido: %s", exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, ERROR_CONSULTA) from exc

    return await repository.search_chunks(
        pool,
        embedding,
        payload.question,
        game_id,
        settings.retrieval_top_k,
        settings.retrieval_candidates,
        w_semantic=settings.retrieval_weight_semantic,
        w_lexical=settings.retrieval_weight_lexical,
    )
