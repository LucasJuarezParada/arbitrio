"""Las configuraciones de recuperación que se comparan entre sí."""

from dataclasses import dataclass

from app.config import Settings

# Profundidad a la que se pide el ranking. Las métricas se calculan luego a
# k=1, 3 y 5 sobre esta misma lista, así que basta una consulta por pregunta y
# configuración en vez de una por cada k.
DEPTH = 10


@dataclass(frozen=True)
class Retriever:
    """Un ajuste concreto de `match_chunks`, con nombre para el informe."""

    name: str
    w_semantic: float
    w_lexical: float
    rrf_k: int = 60
    candidates: int = 40
    note: str = ""


def baselines(settings: Settings) -> tuple[Retriever, ...]:
    """Los dos brazos por separado y el híbrido tal y como lo sirve la API.

    El híbrido toma sus pesos de la configuración en vez de fijarlos aquí: si la
    tabla del informe no midiera exactamente lo que se despliega, sería un
    número bonito sobre una configuración que nadie usa.
    """
    return (
        Retriever(
            name="vectorial",
            w_semantic=1.0,
            w_lexical=0.0,
            note="solo pgvector (coseno sobre HNSW)",
        ),
        Retriever(
            name="lexico",
            w_semantic=0.0,
            w_lexical=1.0,
            note="solo tsvector en español (ts_rank_cd)",
        ),
        Retriever(
            name="hibrido",
            w_semantic=settings.retrieval_weight_semantic,
            w_lexical=settings.retrieval_weight_lexical,
            note=(
                f"RRF de ambos, rrf_k=60, pesos "
                f"{settings.retrieval_weight_semantic:g}/"
                f"{settings.retrieval_weight_lexical:g} — lo que sirve la API"
            ),
        ),
    )

# Barrido de la constante de amortiguación. Un rrf_k pequeño hace que los
# primeros puestos de cada ranking pesen mucho más; uno grande aplana la
# diferencia entre el puesto 1 y el 10. 60 es el valor del paper original y aquí
# se comprueba si merece quedarse.
RRF_SWEEP: tuple[Retriever, ...] = tuple(
    Retriever(
        name=f"hibrido k={k}",
        w_semantic=1.0,
        w_lexical=1.0,
        rrf_k=k,
        note=f"RRF con rrf_k={k}",
    )
    for k in (5, 20, 60, 120)
)

# Barrido de pesos. Es exploratorio, no una búsqueda de hiperparámetros: con 35
# preguntas escritas por la misma persona que escribió el corpus, cualquier peso
# afinado hasta el tercer decimal está aprendiendo el conjunto de prueba. Sirve
# para ver la FORMA de la curva —si un brazo domina o si se compensan— no para
# elegir un número.
WEIGHT_SWEEP: tuple[Retriever, ...] = tuple(
    Retriever(
        name=f"s{w_s:g}/l{w_l:g}",
        w_semantic=w_s,
        w_lexical=w_l,
        note=f"peso semántico {w_s:g}, léxico {w_l:g}",
    )
    for w_s, w_l in ((1.0, 0.5), (1.0, 1.0), (1.0, 2.0), (0.5, 1.0))
)
