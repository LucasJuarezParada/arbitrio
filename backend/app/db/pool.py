"""Pool de conexiones a Postgres con el tipo `vector` registrado."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector_async
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.config import Settings

# Segundos que se espera a Postgres antes de dar la conexión por fallida. Sin
# este tope, una base que no contesta (un proyecto de Supabase pausado, un host
# mal escrito) deja el arranque colgado sin un error en los logs, y Render se
# queda indefinidamente en su pantalla de "waking up". Tiene que ser menor que
# la espera de pool.open() en main.py para que el error real llegue a los logs.
CONNECT_TIMEOUT_SECONDS = 10


async def _configure(conn: psycopg.AsyncConnection) -> None:
    """Enseña a psycopg a hablar el tipo `vector` en cada conexión nueva.

    Sin esto, psycopg envía los embeddings como texto y Postgres rechaza el
    insert por incompatibilidad de tipos.
    """
    conn.row_factory = dict_row
    await register_vector_async(conn)


def create_pool(settings: Settings) -> AsyncConnectionPool:
    return AsyncConnectionPool(
        conninfo=settings.database_url,
        min_size=1,
        max_size=10,
        kwargs={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
        configure=_configure,
        open=False,
        # Supabase corta conexiones ociosas; reciclarlas evita errores
        # esporádicos de "server closed the connection unexpectedly".
        max_idle=300,
    )


@asynccontextmanager
async def transaction(pool: AsyncConnectionPool) -> AsyncIterator[psycopg.AsyncConnection]:
    """Conexión dentro de una transacción; revierte si algo falla."""
    async with pool.connection() as conn, conn.transaction():
        yield conn


SCHEMA_PATH = Path(__file__).parent / "schema.sql"


async def apply_schema(settings: Settings) -> None:
    """Ejecuta schema.sql sobre una conexion recien abierta.

    Se hace fuera del pool a proposito: `create extension vector` tiene que
    haber corrido antes de que `register_vector_async` intente resolver el tipo,
    o toda conexion del pool falla contra una base de datos virgen.

    El script es idempotente, asi que arrancar contra una base ya poblada no
    cambia nada. En Supabase tampoco molesta.
    """
    conn = await psycopg.AsyncConnection.connect(
        settings.database_url,
        autocommit=True,
        connect_timeout=CONNECT_TIMEOUT_SECONDS,
    )
    try:
        await conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
    finally:
        await conn.close()
