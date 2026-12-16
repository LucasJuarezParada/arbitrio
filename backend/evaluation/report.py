"""Agregación de resultados y tablas en Markdown."""

from dataclasses import dataclass
from statistics import mean

from evaluation.dataset import KINDS
from evaluation.metrics import hit_rate_at_k, ndcg_at_k, recall_at_k, reciprocal_rank
from evaluation.runner import QuestionResult, RetrieverResult

# Los k del informe. Se queda corto a propósito: el corpus de la demo tiene
# pocas decenas de fragmentos, así que a k=8 casi todo entra por acumulación y
# la métrica deja de distinguir entre configuraciones. Donde se ve la diferencia
# es en el primer puesto.
REPORT_K = (1, 3, 5)


@dataclass(frozen=True)
class Scores:
    """Medias sobre un conjunto de preguntas."""

    questions: int
    hit_at: dict[int, float]
    recall_at_5: float
    mrr: float
    ndcg_at_5: float


def score(results: tuple[QuestionResult, ...]) -> Scores:
    if not results:
        return Scores(questions=0, hit_at=dict.fromkeys(REPORT_K, 0.0), recall_at_5=0.0,
                      mrr=0.0, ndcg_at_5=0.0)
    hits = [list(r.hits) for r in results]
    totals = [r.relevant_total for r in results]
    return Scores(
        questions=len(results),
        hit_at={k: mean(hit_rate_at_k(h, k) for h in hits) for k in REPORT_K},
        recall_at_5=mean(recall_at_k(h, 5, t) for h, t in zip(hits, totals, strict=True)),
        mrr=mean(reciprocal_rank(h) for h in hits),
        ndcg_at_5=mean(ndcg_at_k(h, 5, t) for h, t in zip(hits, totals, strict=True)),
    )


def _pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def _table(header: list[str], rows: list[list[str]]) -> str:
    separator = ["---"] * len(header)
    lines = [header, separator, *rows]
    return "\n".join("| " + " | ".join(cells) + " |" for cells in lines)


def overall_table(results: list[RetrieverResult]) -> str:
    """Tabla principal: una fila por recuperador."""
    header = ["Recuperador", *[f"Hit@{k}" for k in REPORT_K], "Recall@5", "MRR", "nDCG@5"]
    rows = []
    for result in results:
        s = score(result.results)
        rows.append(
            [
                f"**{result.retriever.name}**",
                *[_pct(s.hit_at[k]) for k in REPORT_K],
                _pct(s.recall_at_5),
                f"{s.mrr:.3f}",
                f"{s.ndcg_at_5:.3f}",
            ]
        )
    return _table(header, rows)


def by_kind_table(results: list[RetrieverResult]) -> str:
    """MRR desglosado por familia de pregunta.

    Es la tabla que explica *por qué* el híbrido gana: el promedio global solo
    dice que gana, no dónde. Aquí se ve que cada brazo aporta en preguntas
    distintas, que es el argumento entero a favor de fusionarlos.
    """
    header = ["Familia", "n", *[r.retriever.name for r in results]]
    rows = []
    for kind in KINDS:
        subsets = [
            tuple(q for q in result.results if q.question.kind == kind) for result in results
        ]
        count = len(subsets[0]) if subsets else 0
        rows.append([kind, str(count), *[f"{score(s).mrr:.3f}" for s in subsets]])
    return _table(header, rows)


def failures(result: RetrieverResult, limit: int = 10) -> list[str]:
    """Preguntas sin ningún acierto en los primeros 5 puestos."""
    misses = [
        f"{q.question.id} ({q.question.kind}): {q.question.question}"
        for q in result.results
        if not any(q.hits[:5])
    ]
    return misses[:limit]
