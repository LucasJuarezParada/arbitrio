"""Tests de coherencia entre el conjunto dorado y el corpus.

Comprueban lo que más fácilmente se rompe sin que nadie se entere: que un
retoque en el texto de un reglamento deje huérfana una anotación. El fallo se
vería igualmente al ejecutar la evaluación, pero allí exige base de datos,
corpus ingestado y cuota de API; aquí salta en milisegundos y sin red.
"""

from collections import Counter

import pytest

from evaluation.dataset import KINDS, QUESTIONS, canonical
from scripts.corpus import BY_SLUG


def _texto(slug: str) -> str:
    """Todo el texto de un reglamento, tal y como se escribe en el PDF."""
    book = BY_SLUG[slug]
    partes = [p for section in book.sections for p in (section.heading, *section.paragraphs)]
    return canonical(" ".join(partes))


class TestIntegridad:
    def test_los_identificadores_no_se_repiten(self):
        repetidos = [qid for qid, n in Counter(q.id for q in QUESTIONS).items() if n > 1]
        assert repetidos == []

    def test_toda_pregunta_apunta_a_un_juego_del_corpus(self):
        desconocidos = sorted({q.game_slug for q in QUESTIONS} - set(BY_SLUG))
        assert desconocidos == []

    def test_toda_pregunta_tiene_familia_conocida(self):
        assert {q.kind for q in QUESTIONS} <= set(KINDS)

    def test_toda_pregunta_tiene_al_menos_un_span(self):
        assert all(q.answer_spans for q in QUESTIONS)


class TestAnotaciones:
    @pytest.mark.parametrize("question", QUESTIONS, ids=lambda q: q.id)
    def test_cada_span_es_literal_en_su_reglamento(self, question):
        texto = _texto(question.game_slug)
        faltan = [span for span in question.answer_spans if canonical(span) not in texto]
        assert faltan == [], f"{question.id}: spans que ya no aparecen literalmente: {faltan}"

    @pytest.mark.parametrize("question", QUESTIONS, ids=lambda q: q.id)
    def test_la_respuesta_no_esta_tambien_en_otro_juego(self, question):
        # Si el mismo texto apareciera en dos reglamentos, la pregunta dejaría de
        # discriminar: el recuperador acertaría el juego equivocado y contaría
        # como fallo aunque hubiera encontrado la frase correcta.
        otros = [
            slug
            for slug in BY_SLUG
            if slug != question.game_slug
            and any(canonical(s) in _texto(slug) for s in question.answer_spans)
        ]
        assert otros == [], f"{question.id}: el texto anotado también está en {otros}"


class TestCobertura:
    def test_todas_las_familias_tienen_preguntas(self):
        familias = Counter(q.kind for q in QUESTIONS)
        vacias = [kind for kind in KINDS if familias[kind] == 0]
        assert vacias == []

    def test_todos_los_juegos_tienen_preguntas(self):
        juegos = {q.game_slug for q in QUESTIONS}
        assert sorted(juegos) == sorted(BY_SLUG)
