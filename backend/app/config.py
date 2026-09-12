"""Configuración de la aplicación, cargada desde entorno o .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- Base de datos -----------------------------------------------------
    # Postgres local (docker-compose) o el pooler de Supabase.
    database_url: str = "postgresql://meeple:meeple@localhost:5433/meeple"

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

    # --- API ---------------------------------------------------------------
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Instancia única de Settings (se lee el entorno una sola vez)."""
    return Settings()
