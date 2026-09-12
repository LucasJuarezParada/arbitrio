"""Contratos de entrada y salida de la API."""

from uuid import UUID

from pydantic import BaseModel, Field


class GameOut(BaseModel):
    id: UUID
    slug: str
    title: str
    publisher: str | None = None
    document_count: int
    chunk_count: int


class IngestOut(BaseModel):
    game_id: UUID
    game_slug: str
    document_id: UUID
    filename: str
    pages: int
    chunks: int
    already_ingested: bool = False


class Source(BaseModel):
    """Fragmento citado en la respuesta, con su procedencia exacta."""

    index: int = Field(description="Número de cita mostrado en el texto: [1], [2]...")
    game_title: str
    filename: str
    section: str | None
    page_start: int
    page_end: int
    excerpt: str
    score: float


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    # Sin juego: busca en todos los reglamentos del corpus.
    game_slug: str | None = None


class AskOut(BaseModel):
    answer: str
    sources: list[Source]
