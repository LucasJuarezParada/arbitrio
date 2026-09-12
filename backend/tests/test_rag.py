"""Tests del formateo de contexto y citas."""

import math

from app.core.gemini import _unit
from app.core.rag import build_prompt, format_context, to_sources
from app.core.slug import slugify


def _fila(**extra):
    fila = {
        "id": "00000000-0000-0000-0000-000000000001",
        "content": "Al final de tu turno robas una carta.",
        "section": "Fin del turno",
        "page_start": 7,
        "page_end": 7,
        "game_id": "00000000-0000-0000-0000-000000000002",
        "game_title": "Catan",
        "filename": "catan.pdf",
        "score": 0.0321,
    }
    return {**fila, **extra}


class TestFormatContext:
    def test_numera_los_fragmentos_desde_uno(self):
        salida = format_context([_fila(), _fila()])
        assert "[1]" in salida
        assert "[2]" in salida

    def test_una_sola_pagina_se_cita_en_singular(self):
        assert "pág. 7" in format_context([_fila()])

    def test_un_rango_de_paginas_se_cita_con_guion(self):
        assert "págs. 7-9" in format_context([_fila(page_end=9)])

    def test_incluye_la_seccion_cuando_existe(self):
        assert "sección: Fin del turno" in format_context([_fila()])

    def test_omite_la_seccion_cuando_es_nula(self):
        assert "sección" not in format_context([_fila(section=None)])


class TestBuildPrompt:
    def test_incluye_pregunta_y_contexto(self):
        prompt = build_prompt("¿Cuántas cartas robo?", [_fila()])
        assert "¿Cuántas cartas robo?" in prompt
        assert "robas una carta" in prompt


class TestToSources:
    def test_los_indices_coinciden_con_los_del_contexto(self):
        fuentes = to_sources([_fila(), _fila()])
        assert [f.index for f in fuentes] == [1, 2]

    def test_recorta_el_extracto_sin_partir_palabras(self):
        fuente = to_sources([_fila(content="palabra " * 100)], excerpt_chars=30)[0]
        assert fuente.excerpt.endswith("…")
        assert len(fuente.excerpt) <= 31

    def test_no_recorta_un_extracto_corto(self):
        assert not to_sources([_fila()])[0].excerpt.endswith("…")


class TestUnit:
    def test_devuelve_vector_de_norma_uno(self):
        assert math.isclose(sum(v * v for v in _unit([3.0, 4.0])), 1.0, rel_tol=1e-9)

    def test_el_vector_cero_no_revienta(self):
        assert _unit([0.0, 0.0]) == [0.0, 0.0]


class TestSlugify:
    def test_quita_tildes_y_signos(self):
        assert slugify("Aventureros al Tren: Europa") == "aventureros-al-tren-europa"

    def test_colapsa_separadores_repetidos(self):
        assert slugify("  Sushi   Go!!  ") == "sushi-go"

    def test_un_titulo_sin_caracteres_validos_cae_al_valor_por_defecto(self):
        assert slugify("???") == "juego"
