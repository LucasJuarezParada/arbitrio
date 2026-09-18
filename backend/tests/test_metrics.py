"""Tests de las métricas de recuperación.

Los casos están escritos a mano con el valor esperado calculado aparte: una
métrica comparada contra su propia implementación no comprueba nada.
"""

from math import log2

import pytest

from evaluation.metrics import (
    hit_rate_at_k,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


class TestHitRate:
    def test_acierto_dentro_de_k(self):
        assert hit_rate_at_k([False, True, False], 3) == 1.0

    def test_acierto_fuera_de_k_no_cuenta(self):
        assert hit_rate_at_k([False, False, True], 2) == 0.0

    def test_sin_aciertos(self):
        assert hit_rate_at_k([False, False], 5) == 0.0


class TestPrecision:
    def test_dos_de_los_primeros_cuatro(self):
        assert precision_at_k([True, False, True, False], 4) == 0.5

    def test_los_huecos_cuentan_como_fallo(self):
        # Solo un resultado devuelto, pero se pidieron 5: precisión 1/5, no 1/1.
        assert precision_at_k([True], 5) == pytest.approx(0.2)

    def test_k_cero(self):
        assert precision_at_k([True], 0) == 0.0


class TestRecall:
    def test_la_mitad_de_los_relevantes(self):
        assert recall_at_k([True, False, False], 3, relevant_total=2) == 0.5

    def test_todos_los_relevantes(self):
        assert recall_at_k([True, True], 2, relevant_total=2) == 1.0

    def test_sin_relevantes_es_cero_y_no_revienta(self):
        assert recall_at_k([False], 1, relevant_total=0) == 0.0


class TestReciprocalRank:
    def test_primer_puesto(self):
        assert reciprocal_rank([True, False]) == 1.0

    def test_tercer_puesto(self):
        assert reciprocal_rank([False, False, True]) == pytest.approx(1 / 3)

    def test_solo_cuenta_el_primer_acierto(self):
        assert reciprocal_rank([False, True, True]) == pytest.approx(0.5)

    def test_sin_aciertos(self):
        assert reciprocal_rank([False, False]) == 0.0


class TestNdcg:
    def test_unico_relevante_en_primer_puesto_es_perfecto(self):
        assert ndcg_at_k([True, False, False], 3, relevant_total=1) == 1.0

    def test_unico_relevante_en_segundo_puesto(self):
        # DCG = 1/log2(3); ideal = 1/log2(2) = 1.
        assert ndcg_at_k([False, True], 2, relevant_total=1) == pytest.approx(1 / log2(3))

    def test_dos_relevantes_en_orden_ideal(self):
        assert ndcg_at_k([True, True, False], 3, relevant_total=2) == 1.0

    def test_dos_relevantes_desordenados(self):
        ideal = 1 / log2(2) + 1 / log2(3)
        obtenido = 1 / log2(2) + 1 / log2(4)
        assert ndcg_at_k([True, False, True], 3, relevant_total=2) == pytest.approx(
            obtenido / ideal
        )

    def test_el_ideal_no_pasa_de_los_relevantes_que_existen(self):
        # Con un solo fragmento relevante, tenerlo primero ya es 1.0 aunque
        # queden cuatro puestos vacíos por delante de k.
        assert ndcg_at_k([True, False, False, False, False], 5, relevant_total=1) == 1.0

    def test_sin_relevantes(self):
        assert ndcg_at_k([False], 5, relevant_total=0) == 0.0
