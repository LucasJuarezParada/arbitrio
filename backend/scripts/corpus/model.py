"""Tipos del corpus sintético."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Section:
    """Epígrafe del reglamento y los párrafos que cuelgan de él."""

    heading: str
    paragraphs: tuple[str, ...]


@dataclass(frozen=True)
class Rulebook:
    """Un reglamento ficticio completo, listo para volcar a PDF."""

    slug: str
    title: str
    publisher: str
    sections: tuple[Section, ...]

    @property
    def filename(self) -> str:
        return f"{self.slug}.pdf"
