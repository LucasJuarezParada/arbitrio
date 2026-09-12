"""Troceado de reglamentos en fragmentos recuperables."""

from dataclasses import dataclass

from app.core.pdf import Page
from app.core.text import is_heading, split_sentences

# Por debajo de esto un fragmento es un resto de solape, no contenido propio.
_MIN_CHUNK_CHARS = 50


@dataclass(frozen=True)
class Chunk:
    """Fragmento listo para embeber, con la traza de dónde salió."""

    ordinal: int
    content: str
    section: str | None
    page_start: int
    page_end: int


@dataclass(frozen=True)
class _Block:
    """Párrafo o epígrafe suelto, con la página de la que procede."""

    text: str
    page: int
    heading: bool


def _blocks(pages: list[Page], limit: int) -> list[_Block]:
    """Aplana las páginas a párrafos, arrastrando el número de página.

    Un párrafo más largo que un fragmento entero se parte por frases: si no, un
    solo bloque desbordaría el objetivo de tamaño él solo.
    """
    out: list[_Block] = []
    for page in pages:
        for raw in page.text.split("\n\n"):
            text = raw.strip()
            if not text:
                continue
            heading = is_heading(text)
            pieces = [text] if heading else split_sentences(text, limit)
            out.extend(_Block(text=p, page=page.number, heading=heading) for p in pieces)
    return out


def _overlap_tail(text: str, size: int) -> str:
    """Cola de `text` de hasta `size` caracteres, cortada por frase completa.

    El solape evita que una regla que cae justo en la frontera entre dos
    fragmentos quede partida y no la recupere ninguno de los dos.
    """
    if size <= 0:
        return ""
    if len(text) <= size:
        return text
    tail = text[-size:]
    pieces = split_sentences(tail, size)
    return pieces[-1] if len(pieces) > 1 else tail


class _Accumulator:
    """Va juntando bloques hasta completar un fragmento del tamaño objetivo."""

    def __init__(self, target: int, overlap: int) -> None:
        self._target = target
        self._overlap = overlap
        self._buffer: list[str] = []
        self._start = 0
        self._end = 0
        # Epígrafe vigente en el documento, que puede cambiar a media página.
        self.section: str | None = None
        # Epígrafe con el que abre el fragmento que se está formando. No es lo
        # mismo: si una sección nueva empieza a mitad de fragmento, el
        # fragmento se sigue etiquetando con aquella en la que comienza.
        self._chunk_section: str | None = None
        self._has_content = False
        self.chunks: list[Chunk] = []

    @property
    def size(self) -> int:
        return sum(len(b) for b in self._buffer)

    def add(self, block: _Block) -> None:
        if block.heading:
            self.section = block.text
            # Un epígrafe que llega antes que cualquier contenido propio da
            # nombre a este fragmento. Si todavía no hay ninguna sección
            # asignada tampoco hay nada que preservar, así que la reclama
            # igualmente: es el caso del primer epígrafe, que suele venir
            # detrás del título del documento.
            if not self._has_content or self._chunk_section is None:
                self._chunk_section = block.text
        else:
            self._has_content = True

        if not self._buffer:
            self._start = block.page
        self._buffer.append(block.text)
        self._end = block.page

        if self.size >= self._target:
            self.flush()

    def flush(self) -> None:
        body = "\n\n".join(self._buffer).strip()
        if not body:
            self._buffer = []
            return
        self.chunks.append(
            Chunk(
                ordinal=len(self.chunks),
                content=body,
                section=self._chunk_section,
                page_start=self._start,
                page_end=self._end,
            )
        )
        carry = _overlap_tail(body, self._overlap)
        self._buffer = [carry] if carry else []
        self._start = self._end
        # El fragmento siguiente arranca en la sección que esté vigente ahora.
        self._chunk_section = self.section
        self._has_content = False


def chunk_pages(
    pages: list[Page],
    target_chars: int = 1200,
    overlap_chars: int = 200,
) -> list[Chunk]:
    """Agrupa párrafos en fragmentos de ~`target_chars`.

    Los epígrafes no se trocean: encabezan el texto que les sigue y se propagan
    como metadato `section`, de modo que cada fragmento sabe a qué parte del
    reglamento pertenece aunque se lea fuera de contexto.
    """
    acc = _Accumulator(target_chars, overlap_chars)
    for block in _blocks(pages, target_chars):
        # Un epígrafe es un buen sitio para cortar si ya hay fragmento hecho.
        if block.heading and acc.size >= target_chars // 2:
            acc.flush()
        acc.add(block)
    acc.flush()
    return [c for c in acc.chunks if len(c.content) >= _MIN_CHUNK_CHARS]
