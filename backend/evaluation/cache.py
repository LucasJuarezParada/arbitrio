"""Caché en disco de los embeddings de las preguntas.

Comparar tres recuperadores sobre las mismas preguntas no debería costar tres
veces la cuota de la API: la pregunta se embebe una vez y el vector se reutiliza
en todas las configuraciones y en todas las ejecuciones posteriores.

La clave incluye el modelo y las dimensiones porque un vector de 768 de
`gemini-embedding-2` no es intercambiable con el de otro modelo: reutilizarlo a
ciegas daría métricas que no corresponden a la configuración que se cree estar
midiendo.
"""

import hashlib
import json
from pathlib import Path

_CACHE_VERSION = 1

# Vive junto a los PDFs generados: `data/` ya está en .gitignore, y la caché es
# un artefacto local, no algo que deba viajar en el repositorio.
CACHE_PATH = Path("data/.embedding-cache.json")


class EmbeddingCache:
    """Diccionario persistente de texto a vector."""

    def __init__(self, path: Path, model: str, dimensions: int) -> None:
        self._path = path
        self._model = model
        self._dimensions = dimensions
        self._entries: dict[str, list[float]] = {}
        self._dirty = False
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            # Una caché corrupta no debe tumbar la evaluación: se descarta y se
            # vuelve a llenar con llamadas reales.
            return
        if raw.get("version") != _CACHE_VERSION:
            return
        self._entries = raw.get("entries", {})

    def _key(self, text: str) -> str:
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]
        return f"{self._model}:{self._dimensions}:{digest}"

    def get(self, text: str) -> list[float] | None:
        return self._entries.get(self._key(text))

    def put(self, text: str, vector: list[float]) -> None:
        self._entries[self._key(text)] = vector
        self._dirty = True

    def save(self) -> None:
        if not self._dirty:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": _CACHE_VERSION, "entries": self._entries}
        self._path.write_text(json.dumps(payload), encoding="utf-8")
        self._dirty = False

    @property
    def size(self) -> int:
        return len(self._entries)
