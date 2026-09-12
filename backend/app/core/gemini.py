"""Cliente de Google Gemini: embeddings y generación con streaming."""

import asyncio
import math
from collections.abc import AsyncIterator, Sequence

from google import genai
from google.genai import types

from app.config import Settings

# La API de embeddings acepta UN texto por petición: si se le manda una lista,
# devuelve un único vector sin error ni aviso. Por eso cada fragmento va en su
# propia llamada y el paralelismo se consigue con concurrencia, no con lotes.
_MAX_CONCURRENCY = 8
_MAX_RETRIES = 3


class GeminiError(RuntimeError):
    """Fallo al hablar con la API de Gemini."""


def _unit(vector: Sequence[float]) -> list[float]:
    """Normaliza a longitud 1.

    Al pedir menos dimensiones de las nativas, Gemini trunca el vector
    (Matryoshka) y deja de devolverlo normalizado. Sin renormalizar, la
    distancia coseno de pgvector se degrada de forma silenciosa.
    """
    norm = math.sqrt(sum(v * v for v in vector))
    if norm == 0:
        return list(vector)
    return [v / norm for v in vector]


class GeminiClient:
    """Envoltorio fino sobre google-genai con los ajustes del proyecto."""

    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key:
            raise GeminiError(
                "Falta GEMINI_API_KEY. Consigue una clave gratuita en "
                "https://aistudio.google.com/apikey"
            )
        self._settings = settings
        self._client = genai.Client(api_key=settings.gemini_api_key)

    async def _embed_one(self, text: str, task_type: str) -> list[float]:
        """Embebe un texto, reintentando con espera creciente."""
        config = types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=self._settings.embedding_dimensions,
        )
        last: Exception | None = None
        for attempt in range(_MAX_RETRIES):
            try:
                response = await self._client.aio.models.embed_content(
                    model=self._settings.embedding_model,
                    contents=text,
                    config=config,
                )
                if not response.embeddings:
                    raise GeminiError("La API no devolvió ningún embedding.")
                return _unit(response.embeddings[0].values)
            except Exception as exc:  # noqa: BLE001 — reintento con backoff
                last = exc
                if attempt < _MAX_RETRIES - 1:
                    await asyncio.sleep(2**attempt)
        raise GeminiError(f"Fallo al generar embeddings: {last}") from last

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embeddings de los fragmentos del reglamento, en el mismo orden.

        `gather` preserva el orden de entrada, lo que importa porque cada vector
        se empareja por posición con su fragmento al insertarlo en la base.
        """
        limiter = asyncio.Semaphore(_MAX_CONCURRENCY)

        async def worker(text: str) -> list[float]:
            async with limiter:
                return await self._embed_one(text, "RETRIEVAL_DOCUMENT")

        vectors = await asyncio.gather(*(worker(t) for t in texts))
        if len(vectors) != len(texts):  # pragma: no cover — red de seguridad
            raise GeminiError(
                f"Se esperaban {len(texts)} embeddings y llegaron {len(vectors)}."
            )
        return list(vectors)

    async def embed_query(self, text: str) -> list[float]:
        """Embedding de la pregunta del usuario.

        Usa un `task_type` distinto al de los documentos a propósito: el modelo
        proyecta pregunta y pasaje en el mismo espacio, lo que mejora el
        emparejamiento frente a embeber ambos como si fueran lo mismo.
        """
        return await self._embed_one(text, "RETRIEVAL_QUERY")

    async def stream_answer(
        self, system_prompt: str, user_prompt: str
    ) -> AsyncIterator[str]:
        """Genera la respuesta token a token.

        Solo se reintenta antes de haber emitido nada: una vez que el primer
        token ha salido hacia el cliente, volver a empezar duplicaria texto ya
        mostrado. Los 503 por saturacion del modelo, que es el fallo mas comun,
        se dan siempre al abrir el flujo, asi que el reintento los cubre.
        """
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.2,  # baja: queremos fidelidad al reglamento, no prosa
            max_output_tokens=2048,
        )
        last: Exception | None = None
        for attempt in range(_MAX_RETRIES):
            emitted = False
            try:
                stream = await self._client.aio.models.generate_content_stream(
                    model=self._settings.generation_model,
                    contents=user_prompt,
                    config=config,
                )
                async for chunk in stream:
                    if chunk.text:
                        emitted = True
                        yield chunk.text
                return
            except Exception as exc:  # noqa: BLE001
                last = exc
                if emitted:
                    raise GeminiError(f"La respuesta se corto a medias: {exc}") from exc
                if attempt < _MAX_RETRIES - 1:
                    await asyncio.sleep(2**attempt)
        raise GeminiError(f"Fallo al generar la respuesta: {last}") from last
