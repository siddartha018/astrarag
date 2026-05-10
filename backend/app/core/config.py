"""
AstraRAG Core Configuration.

Loads all environment variables via Pydantic Settings
with validation and type safety.
"""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # App
    APP_NAME: str = "AstraRAG"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:3001"]

    # JWT
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 1440  # 24 hours

    # PostgreSQL
    DATABASE_URL: str

    # Qdrant
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_COLLECTION: str = "astrarag_chunks"

    # Neo4j
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "astrarag_secret"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # Google Gemini
    GEMINI_API_KEY: str = ""

    # Groq API
    GROQ_API_KEY: str = ""

    # Embedding
    EMBEDDING_MODEL: str = "gemini-embedding-2"
    EMBEDDING_DIMENSION: int = 3072

    # LLM Settings
    LLM_PROVIDER: str = "gemini"  # "gemini" or "groq"
    LLM_MODEL: str = "gemini-3-flash-preview"
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    # Chunking
    CHUNK_SIZE: int = 500
    CHUNK_OVERLAP: int = 100

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


@lru_cache()
def get_settings() -> Settings:
    """Cached settings instance — loaded once per process."""
    return Settings()
