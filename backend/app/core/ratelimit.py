"""Limitador de frecuencia por cliente, en memoria.

Las consultas son públicas a propósito — es el objeto de la aplicación — pero
cada una gasta una llamada de embedding y otra de generación contra una cuota
ajena. Sin ningún tope, un bucle de `curl` agota la cuota de Gemini de la
instancia y deja la demo inservible para todos los demás.

Es una ventana deslizante en memoria del proceso, no un limitador distribuido:
sirve porque el despliegue es de una sola instancia. Con varias réplicas cada
una llevaría su propia cuenta y el tope efectivo se multiplicaría; ahí haría
falta llevar el contador a Redis o al propio Postgres.
"""

from collections import OrderedDict, deque
from time import monotonic


class RateLimiter:
    """Permite `limit` eventos por clave en cada ventana de `window` segundos."""

    def __init__(self, limit: int, window: float, max_keys: int = 4096) -> None:
        self._limit = limit
        self._window = window
        # Tope de claves vigiladas: sin él, una avalancha desde direcciones
        # distintas hace crecer el diccionario sin límite y el limitador pasa
        # de defensa a vector de agotamiento de memoria. Al desbordar se
        # descarta la clave menos reciente, que es la que menos información
        # aporta.
        self._max_keys = max_keys
        self._hits: OrderedDict[str, deque[float]] = OrderedDict()

    @property
    def limit(self) -> int:
        return self._limit

    def check(self, key: str) -> float | None:
        """Registra un evento y devuelve los segundos de espera si se pasa.

        Devuelve `None` cuando la petición cabe en la ventana. El reloj es
        monótono: la hora del sistema puede saltar hacia atrás y dejar una
        ventana abierta para siempre.
        """
        ahora = monotonic()
        marcas = self._hits.get(key)
        if marcas is None:
            marcas = deque()
            self._hits[key] = marcas

        # La clave vuelve al final por uso reciente, para que el desalojo por
        # tamaño se lleve las inactivas.
        self._hits.move_to_end(key)

        limite_ventana = ahora - self._window
        while marcas and marcas[0] <= limite_ventana:
            marcas.popleft()

        if len(marcas) >= self._limit:
            # La ventana se libera cuando caduca la marca más antigua.
            return max(0.0, marcas[0] + self._window - ahora)

        marcas.append(ahora)
        self._evict()
        return None

    def _evict(self) -> None:
        while len(self._hits) > self._max_keys:
            self._hits.popitem(last=False)
