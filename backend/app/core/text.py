"""Reconstrucción del texto de un PDF y detección de epígrafes.

Vive aparte de `pdf` y de `chunking` porque ambos lo necesitan: el extractor
para rehacer los párrafos y el troceador para saber dónde empieza una sección.
"""

import re

# Guion de corte a final de línea: "coloni-\nzar" -> "colonizar".
_HYPHEN_BREAK = re.compile(r"(\w)-\s*\n\s*(\w)")
# Un cierre de frase de verdad, incluyendo comillas o paréntesis finales.
_ENDS_SENTENCE = re.compile(r"[.!?:;][\"'»)\]]?$")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
# Numeración de epígrafe: "3.", "3.2", "4)". Se retira antes de analizar el
# texto porque ese punto no cierra una frase, solo numera la sección.
_NUMBER_PREFIX = re.compile(r"^\d+(?:\.\d+)*[.)]?\s+")
# Viñeta o numeración al principio de línea: abre elemento, nunca continúa.
_LIST_MARKER = re.compile(r"^(?:[-–—•*]|\d+[.)])\s+")
# El cuerpo de un epígrafe empieza en mayúscula.
_HEADING_BODY = re.compile(r"^[A-ZÁÉÍÓÚÑÜ]")
# Proporción de mayúsculas a partir de la cual la línea se considera un
# rótulo ("FIN DE LA PARTIDA") y no una frase corriente.
_UPPERCASE_RATIO = 0.8

_MIN_HEADING_CHARS = 3
_MAX_HEADING_CHARS = 70


def _is_uppercase_dominant(body: str) -> bool:
    letters = [c for c in body if c.isalpha()]
    if not letters:
        return False
    return sum(c.isupper() for c in letters) / len(letters) >= _UPPERCASE_RATIO


def is_heading(line: str) -> bool:
    """¿Esta línea parece el título de una sección del reglamento?

    Solo cuentan como epígrafe las líneas numeradas ("3.2 Fase de comercio") y
    los rótulos en mayúsculas ("FIN DE LA PARTIDA"). Es deliberadamente
    restrictivo: reconocer de más es peor que de menos, porque una línea de
    prosa tomada por epígrafe etiqueta mal la sección de todo lo que venga
    detrás, mientras que un epígrafe no reconocido solo mantiene la etiqueta
    anterior.
    """
    line = line.strip()
    if not (_MIN_HEADING_CHARS <= len(line) <= _MAX_HEADING_CHARS):
        return False
    if line.endswith((".", ",")):
        return False

    numbered = bool(_NUMBER_PREFIX.match(line))
    body = _NUMBER_PREFIX.sub("", line)
    if not body or not _HEADING_BODY.match(body):
        return False
    # Más de una frase significa prosa, no epígrafe.
    if len(_SENTENCE_SPLIT.split(body)) > 1:
        return False
    return numbered or _is_uppercase_dominant(body)


def _continues(previous: str, current: str) -> bool:
    """¿`current` es la continuación de la misma frase que `previous`?

    pypdf devuelve un salto de línea por cada línea impresa, sin distinguir el
    corte a mitad de frase del final de párrafo. Reconstruir esa diferencia es
    lo que permite que los epígrafes sobrevivan a la extracción en vez de
    quedar pegados al párrafo siguiente.
    """
    # Un epígrafe ocupa su propia línea: ni continúa el anterior ni se
    # prolonga en el siguiente.
    if is_heading(previous) or is_heading(current) or _LIST_MARKER.match(current):
        return False
    return not _ENDS_SENTENCE.search(previous)


def normalize(text: str) -> str:
    """Devuelve el texto con un párrafo por bloque, separados por línea en blanco.

    Se prefiere partir de más que de menos: un párrafo dividido de más lo vuelve
    a juntar el troceador, pero un epígrafe fundido con su texto ya no hay quien
    lo recupere.
    """
    text = text.replace("\r\n", "\n").replace("\xa0", " ")
    text = _HYPHEN_BREAK.sub(r"\1\2", text)

    paragraphs: list[str] = []
    # Una línea en blanco es una frontera explícita de párrafo: corta aunque el
    # párrafo anterior se quedara a mitad de frase.
    forced_break = False
    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            forced_break = True
            continue
        if paragraphs and not forced_break and _continues(paragraphs[-1], line):
            paragraphs[-1] = f"{paragraphs[-1]} {line}"
        else:
            paragraphs.append(line)
        forced_break = False
    return "\n\n".join(paragraphs)


def split_sentences(text: str, limit: int) -> list[str]:
    """Parte un párrafo demasiado largo por frases, sin pasar de `limit`."""
    if len(text) <= limit:
        return [text]
    pieces: list[str] = []
    current = ""
    for sentence in _SENTENCE_SPLIT.split(text):
        if current and len(current) + len(sentence) + 1 > limit:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        pieces.append(current)
    return pieces
