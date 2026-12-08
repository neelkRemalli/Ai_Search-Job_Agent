import pytest
from pydantic import SecretStr, ValidationError

from app.config import DEFAULT_GROQ_MODEL, Settings, get_settings


def test_settings_default_and_custom_model():
    default = Settings(groq_api_key="g", tavily_api_key="t")
    assert default.groq_model == DEFAULT_GROQ_MODEL
    assert isinstance(default.groq_api_key, SecretStr)
    assert Settings(
        groq_api_key="g", tavily_api_key="t", groq_model="custom"
    ).groq_model == "custom"


@pytest.mark.parametrize(
    ("groq_key", "tavily_key", "missing"),
    [
        (None, None, ["GROQ_API_KEY", "TAVILY_API_KEY"]),
        (None, "t", ["GROQ_API_KEY"]),
        ("g", None, ["TAVILY_API_KEY"]),
    ],
)
def test_missing_api_keys(monkeypatch, groq_key, tavily_key, missing):
    if groq_key is None:
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
    else:
        monkeypatch.setenv("GROQ_API_KEY", groq_key)
    if tavily_key is None:
        monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    else:
        monkeypatch.setenv("TAVILY_API_KEY", tavily_key)

    with pytest.raises(ValueError) as error:
        get_settings()
    for key in missing:
        assert key in str(error.value)


def test_get_settings_from_environment(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "g")
    monkeypatch.setenv("TAVILY_API_KEY", "t")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    settings = get_settings()
    assert settings.groq_api_key.get_secret_value() == "g"
    assert settings.tavily_api_key.get_secret_value() == "t"
    assert settings.groq_model == DEFAULT_GROQ_MODEL

    monkeypatch.setenv("GROQ_MODEL", "custom")
    assert get_settings().groq_model == "custom"


def test_get_settings_reads_api_security_and_provider_limits(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "groq-secret")
    monkeypatch.setenv("TAVILY_API_KEY", "tavily-secret")
    monkeypatch.setenv("APP_API_KEY", "app-secret")
    monkeypatch.setenv("GROQ_TIMEOUT_SECONDS", "45")
    monkeypatch.setenv("GROQ_MAX_RETRIES", "3")
    monkeypatch.setenv("TAVILY_TIMEOUT_SECONDS", "12")
    monkeypatch.setenv("TAVILY_MAX_RETRIES", "1")
    monkeypatch.setenv("API_RATE_LIMIT_PER_MINUTE", "20")

    settings = get_settings()

    assert settings.app_api_key.get_secret_value() == "app-secret"
    assert settings.groq_timeout_seconds == 45
    assert settings.groq_max_retries == 3
    assert settings.tavily_timeout_seconds == 12
    assert settings.tavily_max_retries == 1
    assert settings.api_rate_limit_per_minute == 20
    assert "app-secret" not in repr(settings)
    assert "groq-secret" not in repr(settings)
    assert "tavily-secret" not in repr(settings)


@pytest.mark.parametrize(
    ("setting", "value"),
    [
        ("GROQ_TIMEOUT_SECONDS", "0"),
        ("GROQ_MAX_RETRIES", "6"),
        ("TAVILY_TIMEOUT_SECONDS", "0"),
        ("TAVILY_MAX_RETRIES", "-1"),
        ("API_RATE_LIMIT_PER_MINUTE", "0"),
    ],
)
def test_get_settings_rejects_invalid_limits(monkeypatch, setting, value):
    monkeypatch.setenv("GROQ_API_KEY", "g")
    monkeypatch.setenv("TAVILY_API_KEY", "t")
    monkeypatch.setenv(setting, value)

    with pytest.raises(ValidationError):
        get_settings()
