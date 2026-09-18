"""Volcado de un reglamento del corpus a PDF."""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

from scripts.corpus.model import Rulebook

# Un salto de página cada dos secciones obliga al troceador a cruzar páginas,
# que es justo el caso que interesa ejercitar.
_SECTIONS_PER_PAGE = 2


def _styles() -> tuple[ParagraphStyle, ParagraphStyle, ParagraphStyle]:
    base = getSampleStyleSheet()
    title = ParagraphStyle("TituloJuego", parent=base["Title"], fontSize=22, spaceAfter=24)
    heading = ParagraphStyle(
        "Epigrafe", parent=base["Heading2"], fontSize=13, spaceBefore=16, spaceAfter=8
    )
    body = ParagraphStyle(
        "Cuerpo", parent=base["BodyText"], fontSize=10.5, leading=15, spaceAfter=9
    )
    return title, heading, body


def build(book: Rulebook, destination: Path) -> Path:
    """Escribe el reglamento en `destination` y devuelve la ruta."""
    title_style, heading_style, body_style = _styles()
    banner = f"{book.title.upper()} — Reglamento oficial"
    doc = SimpleDocTemplate(
        str(destination),
        pagesize=A4,
        leftMargin=2.2 * cm,
        rightMargin=2.2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=banner,
    )

    flow = [Paragraph(banner, title_style), Spacer(1, 12)]
    for index, section in enumerate(book.sections):
        if index and index % _SECTIONS_PER_PAGE == 0:
            flow.append(PageBreak())
        flow.append(Paragraph(section.heading, heading_style))
        flow.extend(Paragraph(p, body_style) for p in section.paragraphs)

    destination.parent.mkdir(parents=True, exist_ok=True)
    doc.build(flow)
    return destination
