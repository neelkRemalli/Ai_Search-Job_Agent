"""Environment configuration and API key validation."""

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, SecretStr, ValidationError, field_validator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


class Settings(BaseModel):
    groq_api_key: SecretStr
    tavily_api_key: SecretStr
    groq_model: str = "openai/gpt-oss-20b"

    @field_validator("groq_api_key", "tavily_api_key")
    @classmethod
    def key_must_not_be_empty(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("API key must not be empty")
        return value

    @field_validator("groq_model")
    @classmethod
    def model_must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("GROQ_MODEL must not be empty")
        return value.strip()


class ConfigurationError(ValueError):
    """Raised when required application configuration is missing or invalid."""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return validated settings from the process environment."""
    values = {
        "groq_api_key": os.getenv("GROQ_API_KEY"),
        "tavily_api_key": os.getenv("TAVILY_API_KEY"),
        "groq_model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
    }
    missing = [name for name in ("GROQ_API_KEY", "TAVILY_API_KEY") if not values[name.lower()]]
    if missing:
        raise ConfigurationError(f"Missing required environment variable(s): {', '.join(missing)}")
    try:
        return Settings(**values)
    except ValidationError as exc:
        raise ConfigurationError("Application configuration is invalid") from exc
