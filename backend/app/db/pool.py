"""Pool de conexiones a Postgres con el tipo `vector` registrado."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector_async
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.config import Settings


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
    conn = await psycopg.AsyncConnection.connect(settings.database_url, autocommit=True)
    try:
        await conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
    finally:
        await conn.close()
