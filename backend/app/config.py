"""Configuración de la aplicación, cargada desde entorno o .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- Base de datos -----------------------------------------------------
    # Postgres local (docker-compose) o el pooler de Supabase.
    database_url: str = "postgresql://arbitrio:arbitrio@localhost:5433/arbitrio"

    # --- Google Gemini -----------------------------------------------------
    gemini_api_key: str = ""
    embedding_model: str = "gemini-embedding-2"
    generation_model: str = "gemini-3.8-flash"
    # Dimensión de salida del embedding. Debe coincidir con vector(N) en
    # schema.sql: cambiarla exige recrear la columna y reindexar.
    embedding_dimensions: int = 768

    # --- Ingesta -----------------------------------------------------------
    chunk_target_chars: int = 1200
    chunk_overlap_chars: int = 200
    max_upload_mb: int = 25

    # --- Recuperación ------------------------------------------------------
    retrieval_top_k: int = 8
    retrieval_candidates: int = 40

    # Peso de cada brazo en la fusión RRF. El léxico pesa el doble porque así lo
    # midió `python -m evaluation` sobre el corpus de ejemplo: a 2:1 el híbrido
    # supera a los dos recuperadores por separado en todas las métricas salvo
    # Recall@5, y sobre todo en las preguntas que se responden distinto en cada
    # juego (MRR 0.833 frente a 0.663 del léxico solo y 0.628 del vectorial).
    #
    # Es un valor medido, no un valor validado: el conjunto de evaluación son 35
    # preguntas escritas por la misma persona que escribió el corpus. La
    # proporción se expone aquí, y no clavada en el SQL, precisamente para poder
    # revisarla contra un corpus real sin tocar la función de búsqueda.
    retrieval_weight_semantic: float = 1.0
    retrieval_weight_lexical: float = 2.0

    # --- API ---------------------------------------------------------------
    cors_origins: str = "http://localhost:5173"

    # Protege subida y borrado de reglamentos. Vacío (el caso local) deja ambos
    # abiertos; con valor, exigen la cabecera X-Admin-Token. En una instancia
    # pública sin esto cualquiera puede agotar la cuota de embeddings subiendo
    # PDFs, o vaciar el corpus con un DELETE.
    admin_token: str = ""

    # Tope de consultas por cliente y ventana. Las preguntas son publicas, pero
    # cada una gasta cuota de Gemini: sin tope, un bucle agota la cuota de la
    # instancia. 0 desactiva el limitador (util en local y en los tests).
    rate_limit_requests: int = 15
    rate_limit_window_seconds: float = 60.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def writes_protected(self) -> bool:
        return bool(self.admin_token)


@lru_cache
def get_settings() -> Settings:
    """Instancia única de Settings (se lee el entorno una sola vez)."""
    return Settings()
