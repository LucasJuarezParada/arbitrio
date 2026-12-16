"""Evaluación de la recuperación.

    python -m evaluation                 # compara vectorial, léxico e híbrido
    python -m evaluation --sweep         # además barre la constante rrf_k
    python -m evaluation --fallos        # lista las preguntas que falla el híbrido

Necesita el corpus ya ingestado y la base en marcha:

    docker compose up -d
    python -m scripts.make_corpus data
    ./scripts/seed.sh
"""

import argparse
import asyncio
import sys

from app.config import get_settings
from app.core.gemini import GeminiClient
from app.db.pool import create_pool
from evaluation.cache import CACHE_PATH, EmbeddingCache
from evaluation.dataset import QUESTIONS
from evaluation.report import by_kind_table, failures, overall_table
from evaluation.retrievers import RRF_SWEEP, WEIGHT_SWEEP, baselines
from evaluation.runner import (
    EmptyGoldSetError,
    build_gold,
    embed_questions,
    load_corpus,
    run_retriever,
)


async def evaluate(sweep: bool, show_failures: bool) -> int:
    settings = get_settings()
    pool = create_pool(settings)
    await pool.open()
    try:
        corpus = await load_corpus(pool)
        if not corpus:
            print(
                "El corpus está vacío. Ingesta los reglamentos con ./scripts/seed.sh "
                "antes de evaluar.",
                file=sys.stderr,
            )
            return 1

        gold = build_gold(QUESTIONS, corpus)
        games = len({c.game_slug for c in corpus})
        print(f"Corpus: {len(corpus)} fragmentos de {games} juegos")
        print(f"Preguntas: {len(QUESTIONS)}\n")

        cache = EmbeddingCache(CACHE_PATH, settings.embedding_model, settings.embedding_dimensions)
        cached_before = cache.size
        vectors = await embed_questions(GeminiClient(settings), cache, QUESTIONS)
        nuevos = cache.size - cached_before
        print(f"Embeddings de preguntas: {nuevos} nuevos, {cached_before} desde caché\n")

        retrievers = list(baselines(settings))
        if sweep:
            retrievers += [*RRF_SWEEP, *WEIGHT_SWEEP]
        results = [await run_retriever(pool, r, QUESTIONS, vectors, gold) for r in retrievers]

        print("## Recuperación\n")
        print(overall_table(results))
        print("\n## MRR por familia de pregunta\n")
        print(by_kind_table(results))

        for retriever in retrievers:
            if retriever.note:
                print(f"\n- **{retriever.name}**: {retriever.note}")

        if show_failures:
            hybrid = next(r for r in results if r.retriever.name == "hibrido")
            misses = failures(hybrid)
            print("\n## Preguntas que el híbrido no resuelve en los 5 primeros\n")
            if not misses:
                print("Ninguna.")
            for miss in misses:
                print(f"- {miss}")
        return 0
    finally:
        await pool.close()


def _run(coro) -> int:
    """Ejecuta la corrutina sobre un bucle que psycopg async admita.

    Mismo motivo que `run.py`: en Windows `asyncio.run` construye un
    ProactorEventLoop y psycopg en modo async lo rechaza. Aquí no hay uvicorn de
    por medio, así que el bucle se elige a mano.
    """
    if sys.platform != "win32":
        return asyncio.run(coro)
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        return runner.run(coro)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evalúa la recuperación del RAG.")
    parser.add_argument("--sweep", action="store_true", help="Barre también la constante rrf_k.")
    parser.add_argument(
        "--fallos", action="store_true", help="Lista las preguntas que falla el híbrido."
    )
    args = parser.parse_args()
    try:
        raise SystemExit(_run(evaluate(sweep=args.sweep, show_failures=args.fallos)))
    except EmptyGoldSetError as exc:
        print(f"Conjunto dorado inconsistente con el corpus:\n  {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
