"""Extracción de texto de PDFs de reglamentos, página a página."""

import hashlib
import io
from dataclasses import dataclass

from pypdf import PdfReader

from app.core.text import normalize

# Por debajo de este umbral la página es una portada o una ilustración.
_MIN_USEFUL_CHARS = 40


@dataclass(frozen=True)
class Page:
    """Una página del reglamento, con su número tal y como lo ve el jugador."""

    number: int  # 1-indexado, para que las citas coincidan con el PDF impreso
    text: str


class PdfExtractionError(ValueError):
    """El PDF no se puede leer o no contiene texto extraíble."""


def extract_pages(data: bytes) -> list[Page]:
    """Devuelve las páginas con texto útil del PDF.

    Las páginas vacías se descartan, pero la numeración original se conserva
    para que las citas sigan apuntando a la página correcta del documento.
    """
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:  # pypdf lanza excepciones muy variadas
        raise PdfExtractionError(f"No se pudo abrir el PDF: {exc}") from exc

    if reader.is_encrypted:
        raise PdfExtractionError("El PDF está protegido con contraseña.")

    pages = [
        Page(number=index, text=normalize(page.extract_text() or ""))
        for index, page in enumerate(reader.pages, start=1)
    ]
    useful = [page for page in pages if len(page.text) >= _MIN_USEFUL_CHARS]

    if not useful:
        raise PdfExtractionError(
            "El PDF no contiene texto extraíble. Si es un escaneado, "
            "necesita pasar antes por OCR."
        )
    return useful


def checksum(data: bytes) -> str:
    """SHA-256 del fichero, para detectar reglamentos ya ingestados."""
    return hashlib.sha256(data).hexdigest()
