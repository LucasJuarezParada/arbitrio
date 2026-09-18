"""Corpus sintético de reglamentos.

El repositorio no puede traer reglamentos reales: tienen copyright. Trae en su
lugar cuatro juegos inventados, escritos de forma que compartan estructura y
vocabulario pero resuelvan las reglas de manera distinta. Ese solapamiento
deliberado es lo que hace que la evaluación de `eval/` mida algo: con un solo
reglamento de seis fragmentos, cualquier recuperador acierta por descarte.
"""

from scripts.corpus import cofradia_del_yunque, puerto_lunar, raiz_de_invierno, ultimo_tranvia
from scripts.corpus.model import Rulebook, Section

RULEBOOKS: tuple[Rulebook, ...] = (
    puerto_lunar.RULEBOOK,
    raiz_de_invierno.RULEBOOK,
    ultimo_tranvia.RULEBOOK,
    cofradia_del_yunque.RULEBOOK,
)

BY_SLUG: dict[str, Rulebook] = {book.slug: book for book in RULEBOOKS}

__all__ = ["BY_SLUG", "RULEBOOKS", "Rulebook", "Section"]
