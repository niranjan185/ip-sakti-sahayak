"""Application configuration management using pydantic-settings.

Loads environment variables from .env files or the host environment,
providing typed and validated configuration across the application.
"""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings schema with sensible defaults for development."""

    # Project metadata
    PROJECT_NAME: str = "IP-SAKTI Sahayak"
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Server settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent.parent
    RAW_DATA_DIRECTORY: str = "./databases"
    PROCESSED_DATA_DIRECTORY: str = "./data/processed"
    CHROMA_PERSIST_DIRECTORY: str = "./data/chroma_db"

    # Embeddings & Vector Store
    EMBEDDING_MODEL_NAME: str = "intfloat/multilingual-e5-small"
    EMBEDDING_QUERY_PREFIX: str = "query: "
    EMBEDDING_PASSAGE_PREFIX: str = "passage: "
    EMBEDDING_BATCH_SIZE: int = 32
    CHROMA_PERSIST_DIRECTORY: str = "./data/chroma_db"
    CHROMA_COLLECTION_NAME: str = "ayurveda_legal_corpus"
    STRUCTURAL_CHUNKS_DIRECTORY: str = "./data/processed/structural_chunks"
    RETRIEVAL_TOP_K_DEFAULT: int = 5

    # Cloud LLM Configuration (deferred to future integration phase)
    LLM_PROVIDER: str = "gemini"
    LLM_API_KEY: Optional[str] = None
    LLM_MODEL_NAME: str = "gemini-2.5-flash"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache()
def get_settings() -> Settings:
    """Cached settings dependency."""
    return Settings()
