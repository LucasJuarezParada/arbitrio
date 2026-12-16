"""Ejecución de la evaluación contra la base de datos real.

No hay dobles ni mocks: se mide la misma función SQL que sirve la API, sobre el
mismo corpus ingestado. Una evaluación contra un índice simulado mediría el
simulador.
"""

import asyncio
from dataclasses import dataclass
from uuid import UUID

from psycopg_pool import AsyncConnectionPool

from app.core.gemini import GeminiClient
from app.db.repository import search_chunks
from evaluation.cache import EmbeddingCache
from evaluation.dataset import Question
from evaluation.retrievers import DEPTH, Retriever

# Tope de embeddings de preguntas en vuelo. El límite real es el de peticiones
# por minuto de la API, no la base de datos.
_EMBED_CONCURRENCY = 4


class EmptyGoldSetError(RuntimeError):
    """Una pregunta anotada no encuentra su respuesta en el corpus ingestado.

    Casi siempre significa una de dos cosas: que el corpus en la base está
    desactualizado respecto a `scripts/corpus/`, o que el texto anotado se
    reescribió y el span dejó de ser literal. En ambos casos la evaluación
    entera dejaría de ser comparable, así que se corta en vez de reportar un
    cero que parecería un fallo del recuperador.
    """


@dataclass(frozen=True)
class ChunkRow:
    """Un fragmento del corpus tal y como está almacenado."""

    id: UUID
    content: str
    game_slug: str


@dataclass(frozen=True)
class QuestionResult:
    """Lo que hizo un recuperador con una pregunta."""

    question: Question
    hits: tuple[bool, ...]
    relevant_total: int


@dataclass(frozen=True)
class RetrieverResult:
    retriever: Retriever
    results: tuple[QuestionResult, ...]


async def load_corpus(pool: AsyncConnectionPool) -> list[ChunkRow]:
    """Todos los fragmentos con el slug de su juego.

    El corpus de esta demo son decenas de fragmentos, así que traerlo entero
    para calcular el conjunto dorado es más barato y más exacto que intentar
    deducirlo de lo que devuelva la búsqueda.
    """
    async with pool.connection() as conn:
        cur = await conn.execute(
            """
            select c.id, c.content, g.slug as game_slug
            from chunks c
            join games g on g.id = c.game_id
            order by g.slug, c.ordinal;
            """
        )
        rows = await cur.fetchall()
    return [ChunkRow(id=r["id"], content=r["content"], game_slug=r["game_slug"]) for r in rows]


def gold_set(question: Question, corpus: list[ChunkRow]) -> set[UUID]:
    """Fragmentos que responden la pregunta, en el juego correcto.

    La condición de juego es la mitad del ejercicio: el corpus tiene reglas
    equivalentes con respuestas distintas en varios juegos, y recuperar la del
    juego equivocado es un fallo, no un acierto parcial.
    """
    return {
        chunk.id
        for chunk in corpus
        if chunk.game_slug == question.game_slug and question.matches(chunk.content)
    }


def build_gold(questions: tuple[Question, ...], corpus: list[ChunkRow]) -> dict[str, set[UUID]]:
    gold = {q.id: gold_set(q, corpus) for q in questions}
    empty = sorted(qid for qid, chunks in gold.items() if not chunks)
    if empty:
        raise EmptyGoldSetError(
            "Sin fragmento relevante para: "
            + ", ".join(empty)
            + ". Regenera el corpus y vuelve a ingestarlo (scripts/seed.sh)."
        )
    return gold


async def embed_questions(
    client: GeminiClient, cache: EmbeddingCache, questions: tuple[Question, ...]
) -> dict[str, list[float]]:
    """Vector de cada pregunta, tirando de caché cuando ya se calculó."""
    pending = [q for q in questions if cache.get(q.question) is None]
    limiter = asyncio.Semaphore(_EMBED_CONCURRENCY)

    async def worker(question: Question) -> tuple[str, list[float]]:
        async with limiter:
            return question.question, await client.embed_query(question.question)

    for text, vector in await asyncio.gather(*(worker(q) for q in pending)):
        cache.put(text, vector)
    cache.save()

    return {q.id: cache.get(q.question) for q in questions}  # type: ignore[misc]


async def run_retriever(
    pool: AsyncConnectionPool,
    retriever: Retriever,
    questions: tuple[Question, ...],
    vectors: dict[str, list[float]],
    gold: dict[str, set[UUID]],
) -> RetrieverResult:
    """Lanza todas las preguntas contra una configuración y anota los aciertos."""
    results = []
    for question in questions:
        rows = await search_chunks(
            pool,
            query_embedding=vectors[question.id],
            query_text=question.question,
            # Sin filtro de juego a propósito: la pregunta nombra el juego y el
            # recuperador tiene que deducirlo del texto. Filtrar por game_id
            # aquí convertiría las preguntas de colisión en triviales y la
            # evaluación diría que todo funciona de maravilla.
            game_id=None,
            top_k=DEPTH,
            candidates=retriever.candidates,
            rrf_k=retriever.rrf_k,
            w_semantic=retriever.w_semantic,
            w_lexical=retriever.w_lexical,
        )
        relevant = gold[question.id]
        hits = tuple(row["id"] in relevant for row in rows)
        results.append(
            QuestionResult(question=question, hits=hits, relevant_total=len(relevant))
        )
    return RetrieverResult(retriever=retriever, results=tuple(results))
