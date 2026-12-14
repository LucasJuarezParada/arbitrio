"""Tests del tope de espera al conectar con Postgres.

Sin `connect_timeout`, una base de datos que no contesta (un proyecto de
Supabase pausado, un host mal escrito) deja el arranque colgado sin un error
en los logs, y Render se queda indefinidamente en su pantalla de "waking up".
"""

from app.config import Settings
from app.db import pool as pool_module
from app.db.pool import CONNECT_TIMEOUT_SECONDS, apply_schema, create_pool


def _settings() -> Settings:
    return Settings(_env_file=None)


class _FakeConnection:
    async def execute(self, _sql: str) -> None:
        return None

    async def close(self) -> None:
        return None


async def test_apply_schema_limita_la_espera_al_conectar(monkeypatch):
    received: dict = {}

    async def fake_connect(conninfo, **kwargs):
        received.update(kwargs)
        return _FakeConnection()

    monkeypatch.setattr(pool_module.psycopg.AsyncConnection, "connect", fake_connect)

    await apply_schema(_settings())

    assert received["connect_timeout"] == CONNECT_TIMEOUT_SECONDS


def test_el_pool_limita_la_espera_al_conectar():
    pool = create_pool(_settings())

    assert pool.kwargs["connect_timeout"] == CONNECT_TIMEOUT_SECONDS


def test_el_timeout_es_menor_que_la_espera_del_pool():
    # pool.open() espera 15 s en main.py: cada intento de conexión tiene que
    # caber dentro, o el pool se rinde sin haber visto el error real.
    assert 0 < CONNECT_TIMEOUT_SECONDS < 15
