import pytest
from pydantic import SecretStr, ValidationError

from app.config import ConfigurationError, Settings, get_settings


def test_settings_default_and_custom_model():
    default = Settings(groq_api_key="g", tavily_api_key="t")
    assert default.groq_model == "openai/gpt-oss-20b"
    assert isinstance(default.groq_api_key, SecretStr)
    assert Settings(groq_api_key="g", tavily_api_key="t", groq_model="custom").groq_model == "custom"


def test_settings_validate_empty_keys():
    with pytest.raises(ValidationError):
        Settings(groq_api_key="", tavily_api_key="t")


def test_missing_api_keys(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    get_settings.cache_clear()
    with pytest.raises(ConfigurationError, match="GROQ_API_KEY"):
        get_settings()
    get_settings.cache_clear()


def test_get_settings_from_environment(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "g")
    monkeypatch.setenv("TAVILY_API_KEY", "t")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    get_settings.cache_clear()
    assert get_settings().groq_model == "openai/gpt-oss-20b"
    monkeypatch.setenv("GROQ_MODEL", "custom")
    get_settings.cache_clear()
    assert get_settings().groq_model == "custom"
    get_settings.cache_clear()
