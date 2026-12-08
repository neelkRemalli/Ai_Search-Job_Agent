from types import SimpleNamespace
from unittest.mock import Mock

from app.agent import SYSTEM_PROMPT, create_job_agent
from app.tools import search_jobs


def test_create_job_agent_configures_provider_timeout_and_retries(monkeypatch):
    settings = SimpleNamespace(
        groq_model="test-model",
        groq_api_key=SimpleNamespace(get_secret_value=lambda: "test-groq-key"),
        groq_timeout_seconds=45.0,
        groq_max_retries=3,
    )
    model = object()
    create_chat_model = Mock(return_value=model)
    create_agent = Mock(return_value="agent")
    monkeypatch.setattr("app.agent.get_settings", lambda: settings)
    monkeypatch.setattr("app.agent.ChatGroq", create_chat_model)
    monkeypatch.setattr("app.agent.create_agent", create_agent)

    assert create_job_agent() == "agent"
    create_chat_model.assert_called_once_with(
        model="test-model",
        api_key="test-groq-key",
        timeout=45.0,
        max_retries=3,
    )
    create_agent.assert_called_once_with(
        model=model,
        tools=[search_jobs],
        system_prompt=SYSTEM_PROMPT,
    )
