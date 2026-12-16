"""Genera los PDFs del corpus sintético.

Uso:
    python -m scripts.make_corpus [destino]        # los cuatro reglamentos
    python -m scripts.make_corpus [destino] --solo puerto-lunar

El destino por defecto es `data/`. Se ejecuta como módulo para que el paquete
`scripts.corpus` sea importable sin tocar sys.path.
"""

import argparse
from pathlib import Path

from scripts.corpus import BY_SLUG, RULEBOOKS
from scripts.corpus.render import build


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera los reglamentos de ejemplo en PDF.")
    parser.add_argument(
        "destino",
        nargs="?",
        default="data",
        type=Path,
        help="Carpeta de salida (por defecto: data)",
    )
    parser.add_argument(
        "--solo",
        choices=sorted(BY_SLUG),
        help="Genera un único reglamento en vez de los cuatro.",
    )
    args = parser.parse_args()

    books = (BY_SLUG[args.solo],) if args.solo else RULEBOOKS
    for book in books:
        path = build(book, args.destino / book.filename)
        # Sin caracteres fuera de ASCII: la consola de Windows usa cp1252 por
        # defecto y una flecha Unicode aquí revienta el script con
        # UnicodeEncodeError antes de terminar de generar el corpus.
        print(f"{book.title}: {path}")


if __name__ == "__main__":
    main()
