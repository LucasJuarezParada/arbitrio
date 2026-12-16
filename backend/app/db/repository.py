"""Acceso a datos. Todo el SQL del proyecto vive aquí."""

from typing import Any
from uuid import UUID

import psycopg
from pgvector import Vector
from psycopg_pool import AsyncConnectionPool

from app.core.chunking import Chunk
from app.db.pool import transaction


async def list_games(pool: AsyncConnectionPool) -> list[dict[str, Any]]:
    """Juegos con al menos un reglamento ingestado, con su recuento."""
    async with pool.connection() as conn:
        cur = await conn.execute(
            """
            select g.id, g.slug, g.title, g.publisher,
                   count(distinct d.id) as document_count,
                   count(c.id)          as chunk_count
            from games g
            left join documents d on d.game_id = g.id
            left join chunks c    on c.game_id = g.id
            group by g.id
            order by g.title;
            """
        )
        return await cur.fetchall()


async def get_or_create_game(
    conn: psycopg.AsyncConnection, slug: str, title: str, publisher: str | None
) -> UUID:
    """Inserta el juego si no existía; devuelve su id en cualquier caso."""
    cur = await conn.execute(
        """
        insert into games (slug, title, publisher)
        values (%s, %s, %s)
        on conflict (slug) do update set title = excluded.title
        returning id;
        """,
        (slug, title, publisher),
    )
    row = await cur.fetchone()
    return row["id"]


async def find_document(
    conn: psycopg.AsyncConnection, game_id: UUID, checksum: str
) -> dict[str, Any] | None:
    cur = await conn.execute(
        "select id, filename from documents where game_id = %s and checksum = %s;",
        (game_id, checksum),
    )
    return await cur.fetchone()


async def insert_document(
    conn: psycopg.AsyncConnection,
    game_id: UUID,
    filename: str,
    pages: int,
    checksum: str,
) -> UUID:
    cur = await conn.execute(
        """
        insert into documents (game_id, filename, page_count, checksum)
        values (%s, %s, %s, %s)
        returning id;
        """,
        (game_id, filename, pages, checksum),
    )
    row = await cur.fetchone()
    return row["id"]


async def insert_chunks(
    conn: psycopg.AsyncConnection,
    document_id: UUID,
    game_id: UUID,
    chunks: list[Chunk],
    embeddings: list[list[float]],
) -> int:
    """Inserta fragmentos y sus vectores en una sola orden."""
    rows = [
        (
            document_id,
            game_id,
            chunk.ordinal,
            chunk.content,
            chunk.section,
            chunk.page_start,
            chunk.page_end,
            Vector(embedding),
        )
        for chunk, embedding in zip(chunks, embeddings, strict=True)
    ]
    async with conn.cursor() as cur:
        await cur.executemany(
            """
            insert into chunks (document_id, game_id, ordinal, content,
                                section, page_start, page_end, embedding)
            values (%s, %s, %s, %s, %s, %s, %s, %s)
            on conflict (document_id, ordinal) do nothing;
            """,
            rows,
        )
    return len(rows)


async def search_chunks(
    pool: AsyncConnectionPool,
    query_embedding: list[float],
    query_text: str,
    game_id: UUID | None,
    top_k: int,
    candidates: int,
    rrf_k: int = 60,
    w_semantic: float = 1.0,
    w_lexical: float = 1.0,
) -> list[dict[str, Any]]:
    """Búsqueda híbrida (vectorial + léxica) fusionada con RRF en Postgres.

    Los tipos van marcados de forma explícita: Postgres resuelve qué función
    llamar por la firma exacta, y sin las conversiones un entero pequeño llega
    como `smallint` y el vector como `double precision[]`, con lo que no
    encuentra ninguna `match_chunks` que encaje.

    `rrf_k` y los pesos quedan expuestos para que la evaluación de `eval/` pueda
    apagar un recuperador o barrer la constante sin duplicar este SQL. La API en
    producción usa siempre los valores por defecto.
    """
    async with pool.connection() as conn:
        cur = await conn.execute(
            "select * from match_chunks("
            "%s::vector, %s::text, %s::uuid, %s::int, %s::int, %s::int, "
            "%s::double precision, %s::double precision);",
            (
                Vector(query_embedding),
                query_text,
                game_id,
                top_k,
                candidates,
                rrf_k,
                w_semantic,
                w_lexical,
            ),
        )
        return await cur.fetchall()


async def delete_game(pool: AsyncConnectionPool, slug: str) -> bool:
    """Borra un juego y, en cascada, sus documentos y fragmentos."""
    async with transaction(pool) as conn:
        cur = await conn.execute("delete from games where slug = %s returning id;", (slug,))
        return await cur.fetchone() is not None
