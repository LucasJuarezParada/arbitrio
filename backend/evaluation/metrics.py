"""Métricas de recuperación.

Todas operan sobre lo mismo: la lista de aciertos del ranking, en orden, como
booleanos. Separarlas del acceso a datos permite testearlas con casos escritos a
mano, que es donde de verdad se comprueba que un nDCG está bien calculado.
"""

from math import log2

# Relevancia binaria: un fragmento contiene la respuesta o no la contiene. No
# hay grados intermedios en este corpus, así que las ganancias de nDCG son 0 o 1.
_GAIN = 1.0


def hit_rate_at_k(hits: list[bool], k: int) -> float:
    """1.0 si algún fragmento relevante aparece en los primeros k."""
    return float(any(hits[:k]))


def precision_at_k(hits: list[bool], k: int) -> float:
    """Fracción de los primeros k que son relevantes.

    El denominador es k y no `len(hits[:k])`: si la búsqueda devuelve menos de k
    resultados, los huecos cuentan como fallos. Dividir por lo devuelto premiaría
    a un recuperador por ser corto.
    """
    if k <= 0:
        return 0.0
    return sum(hits[:k]) / k


def recall_at_k(hits: list[bool], k: int, relevant_total: int) -> float:
    """Fracción del total de fragmentos relevantes que caen en los primeros k."""
    if relevant_total <= 0:
        return 0.0
    return sum(hits[:k]) / relevant_total


def reciprocal_rank(hits: list[bool]) -> float:
    """1/posición del primer acierto, 0 si no hay ninguno.

    Es la métrica que más importa aquí: el modelo recibe los fragmentos
    numerados y cita por posición, así que un acierto en el puesto 1 no vale lo
    mismo que el mismo acierto en el puesto 7.
    """
    for index, hit in enumerate(hits, start=1):
        if hit:
            return 1.0 / index
    return 0.0


def _dcg(hits: list[bool], k: int) -> float:
    return sum(_GAIN / log2(index + 1) for index, hit in enumerate(hits[:k], start=1) if hit)


def ndcg_at_k(hits: list[bool], k: int, relevant_total: int) -> float:
    """DCG normalizado contra el ranking ideal.

    El ideal no es "k aciertos" sino `min(k, relevant_total)`: una pregunta con
    un solo fragmento relevante ya tiene nDCG 1.0 cuando ese fragmento sale
    primero, y penalizarla por no llenar los k puestos mediría el corpus, no el
    recuperador.
    """
    ideal_hits = min(k, relevant_total)
    if ideal_hits <= 0:
        return 0.0
    ideal = sum(_GAIN / log2(index + 1) for index in range(1, ideal_hits + 1))
    return _dcg(hits, k) / ideal
