"""Orquestación del RAG: recuperar, construir el prompt, generar."""

from collections.abc import AsyncIterator
from typing import Any

from app.core.gemini import GeminiClient
from app.models.schemas import Source

SYSTEM_PROMPT = """\
Eres un árbitro de juegos de mesa. Respondes dudas de reglas apoyándote \
ÚNICAMENTE en los fragmentos de reglamento que se te proporcionan.

Reglas de obligado cumplimiento:
1. No uses conocimiento previo sobre el juego. Si los fragmentos no contienen \
la respuesta, dilo con claridad: "El reglamento que tengo no cubre esto." No \
inventes ni deduzcas reglas que no estén escritas.
2. Cita SIEMPRE la fuente con su número entre corchetes justo después de cada \
afirmación: "Robas dos cartas [1]." Puedes citar varias: "[1][3]".
3. Si los fragmentos se contradicen, señálalo en vez de elegir uno en silencio.
4. Responde en español, directo y breve. Empieza por la respuesta; los matices \
después.
5. Para preguntas de procedimiento, usa una lista numerada de pasos.
"""


def format_context(rows: list[dict[str, Any]]) -> str:
    """Serializa los fragmentos recuperados tal y como los verá el modelo."""
    blocks = []
    for index, row in enumerate(rows, start=1):
        location = f"pág. {row['page_start']}"
        if row["page_end"] != row["page_start"]:
            location = f"págs. {row['page_start']}-{row['page_end']}"
        header = f"[{index}] {row['game_title']} — {location}"
        if row["section"]:
            header += f" — sección: {row['section']}"
        blocks.append(f"{header}\n{row['content']}")
    return "\n\n---\n\n".join(blocks)


def build_prompt(question: str, rows: list[dict[str, Any]]) -> str:
    return (
        f"FRAGMENTOS DEL REGLAMENTO:\n\n{format_context(rows)}\n\n"
        f"---\n\nPREGUNTA DEL JUGADOR: {question}"
    )


def to_sources(rows: list[dict[str, Any]], excerpt_chars: int = 320) -> list[Source]:
    """Convierte filas de la búsqueda en citas mostrables en la interfaz."""
    return [
        Source(
            index=index,
            game_title=row["game_title"],
            filename=row["filename"],
            section=row["section"],
            page_start=row["page_start"],
            page_end=row["page_end"],
            excerpt=_truncate(row["content"], excerpt_chars),
            score=round(float(row["score"]), 5),
        )
        for index, row in enumerate(rows, start=1)
    ]


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"


async def stream_answer(
    client: GeminiClient, question: str, rows: list[dict[str, Any]]
) -> AsyncIterator[str]:
    """Respuesta en streaming, o aviso si no hubo nada que recuperar.

    El corte se hace aquí y no en el modelo: si la búsqueda no devuelve nada,
    llamar al LLM solo sirve para que responda de memoria, que es justo lo que
    un árbitro de reglas no debe hacer.
    """
    if not rows:
        yield (
            "No he encontrado nada en los reglamentos cargados que responda a esto. "
            "Puede que el juego no esté subido todavía, o que la pregunta use "
            "términos distintos a los del reglamento."
        )
        return
    async for token in client.stream_answer(SYSTEM_PROMPT, build_prompt(question, rows)):
        yield token
