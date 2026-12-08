import os

from dotenv import load_dotenv
from pydantic import BaseModel, Field, SecretStr


DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"

# Populate os.environ from the project's local dotenv file.
load_dotenv()


class Settings(BaseModel):
    """Validated runtime settings, with API keys masked as secrets."""

    groq_api_key: SecretStr
    tavily_api_key: SecretStr
    app_api_key: SecretStr | None = None
    groq_model: str = DEFAULT_GROQ_MODEL
    groq_timeout_seconds: float = Field(default=30.0, gt=0, le=180)
    groq_max_retries: int = Field(default=2, ge=0, le=5)
    tavily_timeout_seconds: float = Field(default=10.0, gt=0, le=120)
    tavily_max_retries: int = Field(default=2, ge=0, le=5)
    api_rate_limit_per_minute: int = Field(default=30, ge=1, le=600)


def get_settings() -> Settings:
    """Build settings from environment variables and reject missing API keys."""

    values = {
        "groq_api_key": os.environ.get("GROQ_API_KEY"),
        "tavily_api_key": os.environ.get("TAVILY_API_KEY"),
        "app_api_key": os.environ.get("APP_API_KEY"),
        "groq_model": os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL),
        "groq_timeout_seconds": os.environ.get("GROQ_TIMEOUT_SECONDS", "30"),
        "groq_max_retries": os.environ.get("GROQ_MAX_RETRIES", "2"),
        "tavily_timeout_seconds": os.environ.get("TAVILY_TIMEOUT_SECONDS", "10"),
        "tavily_max_retries": os.environ.get("TAVILY_MAX_RETRIES", "2"),
        "api_rate_limit_per_minute": os.environ.get(
            "API_RATE_LIMIT_PER_MINUTE", "30"
        ),
    }

    missing = [
        env_name
        for env_name, value in (
            ("GROQ_API_KEY", values["groq_api_key"]),
            ("TAVILY_API_KEY", values["tavily_api_key"]),
        )
        if not value
    ]

    if missing:
        raise ValueError(
            f"Required environment variable(s) missing: {', '.join(missing)}"
        )

    return Settings(**values)
