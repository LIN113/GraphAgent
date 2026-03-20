"""Configuration module for NL2Cypher Agent."""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# Find .env file in project root or parent directories
_env_path = Path(__file__).parent.parent / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(_env_path) if _env_path.exists() else None,
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    # LLM API Configuration
    LLM_API_BASE: str
    LLM_API_KEY: str
    LLM_MODEL_NAME: str

    # Neo4j Configuration
    NEO4J_URI: str
    NEO4J_USER: str
    NEO4J_PASSWORD: str

    # Application Configuration
    CYPHER_TIMEOUT: int = 5  # seconds


# Global settings instance
settings = Settings()
