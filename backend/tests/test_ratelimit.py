"""Tests del limitador de consultas.

Las preguntas son públicas porque es el objeto de la aplicación, pero cada una
gasta cuota de Gemini. Esto protege la ventana; el reloj se falsea para no
tener que esperarla de verdad en los tests.
"""

import pytest

from app.core.ratelimit import RateLimiter


@pytest.fixture
def reloj(monkeypatch):
    """Sustituye el reloj monótono por uno que avanza a mano."""
    actual = {"t": 1000.0}
    monkeypatch.setattr("app.core.ratelimit.monotonic", lambda: actual["t"])

    def avanzar(segundos: float) -> None:
        actual["t"] += segundos

    return avanzar


class TestVentana:
    def test_permite_hasta_el_tope(self, reloj):
        limitador = RateLimiter(limit=3, window=60)
        assert [limitador.check("ip") for _ in range(3)] == [None, None, None]

    def test_rechaza_al_pasarse(self, reloj):
        limitador = RateLimiter(limit=2, window=60)
        limitador.check("ip")
        limitador.check("ip")
        assert limitador.check("ip") == pytest.approx(60)

    def test_la_espera_decrece_con_el_tiempo(self, reloj):
        limitador = RateLimiter(limit=1, window=60)
        limitador.check("ip")
        reloj(20)
        assert limitador.check("ip") == pytest.approx(40)

    def test_vuelve_a_permitir_al_caducar_la_ventana(self, reloj):
        limitador = RateLimiter(limit=1, window=60)
        limitador.check("ip")
        reloj(61)
        assert limitador.check("ip") is None

    def test_la_ventana_es_deslizante_no_por_bloques(self, reloj):
        # Con ventana por bloques, agotar el tope al final de un bloque dejaria
        # pasar otro tope entero un instante despues.
        limitador = RateLimiter(limit=2, window=60)
        limitador.check("ip")
        reloj(59)
        limitador.check("ip")
        reloj(2)  # caduca la primera marca, no la segunda
        assert limitador.check("ip") is None
        assert limitador.check("ip") is not None

    def test_un_intento_rechazado_no_alarga_el_castigo(self, reloj):
        # El intento que se rechaza no se apunta: si se apuntara, insistir
        # mantendria la ventana llena indefinidamente.
        limitador = RateLimiter(limit=1, window=60)
        limitador.check("ip")
        reloj(30)
        limitador.check("ip")  # rechazado
        reloj(31)
        assert limitador.check("ip") is None


class TestAislamientoEntreClientes:
    def test_cada_clave_lleva_su_cuenta(self, reloj):
        limitador = RateLimiter(limit=1, window=60)
        assert limitador.check("uno") is None
        assert limitador.check("dos") is None
        assert limitador.check("uno") is not None


class TestDesalojo:
    def test_no_crece_sin_limite(self, reloj):
        # Sin tope de claves, una avalancha desde direcciones distintas
        # convertiria el limitador en un agotamiento de memoria.
        limitador = RateLimiter(limit=1, window=60, max_keys=10)
        for i in range(500):
            limitador.check(f"ip-{i}")
        assert len(limitador._hits) <= 10

    def test_desaloja_la_clave_menos_reciente(self, reloj):
        limitador = RateLimiter(limit=1, window=60, max_keys=2)
        limitador.check("vieja")
        limitador.check("media")
        limitador.check("nueva")
        # "vieja" se ha desalojado, asi que vuelve a entrar como si fuera nueva.
        assert limitador.check("vieja") is None
        # "nueva" sigue vigilada y su cuenta se mantiene.
        assert limitador.check("nueva") is not None
