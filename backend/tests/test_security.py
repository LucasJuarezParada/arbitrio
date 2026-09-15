"""Tests de la guardia que protege las escrituras sobre el corpus.

La instancia pública deja abiertos los endpoints de lectura, pero ingesta y
borrado quedan detrás de un token: sin él, cualquiera puede agotar la cuota de
embeddings subiendo PDFs o vaciar el corpus con un DELETE.
"""

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.api.security import client_key, require_admin
from app.config import Settings


def _settings(token: str = "") -> Settings:
    # _env_file=None: si no, pydantic-settings lee el .env del desarrollador y
    # el resultado del test depende de su máquina.
    return Settings(admin_token=token, _env_file=None)


class TestSinTokenConfigurado:
    def test_deja_pasar_sin_cabecera(self):
        # El caso del desarrollo local: exigir la cabecera solo estorbaría.
        assert require_admin(_settings(), None) is None

    def test_deja_pasar_aunque_llegue_cabecera(self):
        assert require_admin(_settings(), "lo-que-sea") is None


class TestConTokenConfigurado:
    def test_acepta_el_token_correcto(self):
        assert require_admin(_settings("secreto"), "secreto") is None

    def test_rechaza_la_ausencia_de_cabecera(self):
        with pytest.raises(HTTPException) as exc:
            require_admin(_settings("secreto"), None)
        assert exc.value.status_code == 401

    def test_rechaza_un_token_distinto(self):
        with pytest.raises(HTTPException) as exc:
            require_admin(_settings("secreto"), "otro")
        assert exc.value.status_code == 401

    def test_rechaza_un_prefijo_del_token(self):
        # compare_digest no corta en el primer carácter que difiere, pero el
        # rechazo tiene que seguir siendo por valor completo, no por prefijo.
        with pytest.raises(HTTPException) as exc:
            require_admin(_settings("secreto"), "secr")
        assert exc.value.status_code == 401

    def test_rechaza_cabecera_con_acentos_sin_reventar(self):
        # compare_digest sobre str exige ASCII puro: comparar bytes es lo que
        # convierte esto en un 401 en vez de un TypeError, o sea un 500.
        with pytest.raises(HTTPException) as exc:
            require_admin(_settings("secreto"), "contraseña")
        assert exc.value.status_code == 401


def _peticion(cabeceras: dict[str, str] | None = None, cliente=("10.0.0.1", 40000)) -> Request:
    return Request(
        {
            "type": "http",
            "headers": [
                (k.lower().encode(), v.encode()) for k, v in (cabeceras or {}).items()
            ],
            "client": cliente,
        }
    )


class TestClientKey:
    def test_usa_la_direccion_directa_sin_proxy(self):
        assert client_key(_peticion()) == "10.0.0.1"

    def test_prefiere_x_forwarded_for(self):
        # Detrás del proxy de Render la dirección directa es la del proxy, la
        # misma para todos: contar por ahí metería a todo el mundo en un cubo.
        peticion = _peticion({"X-Forwarded-For": "203.0.113.7"})
        assert client_key(peticion) == "203.0.113.7"

    def test_toma_el_primer_salto_de_la_cadena(self):
        peticion = _peticion({"X-Forwarded-For": "203.0.113.7, 70.41.3.18, 150.172.238.178"})
        assert client_key(peticion) == "203.0.113.7"

    def test_ignora_una_cabecera_vacia(self):
        assert client_key(_peticion({"X-Forwarded-For": "  "})) == "10.0.0.1"

    def test_no_revienta_sin_cliente(self):
        # Ocurre con transportes en memoria, como los del propio test de FastAPI.
        assert client_key(_peticion(cliente=None)) == "desconocido"
