from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.service import ServiceError, run_agent


def test_run_agent_returns_final_answer(monkeypatch):
    invoke = Mock(return_value={"messages": [SimpleNamespace(content="Found roles.")]})
    monkeypatch.setattr("app.service.agent.invoke", invoke)

    assert run_agent("  find jobs  ") == "Found roles."
    invoke.assert_called_once_with(
        {"messages": [{"role": "user", "content": "find jobs"}]}
    )


@pytest.mark.parametrize("user_request", ["", "  "])
def test_run_agent_rejects_empty_request(monkeypatch, user_request):
    invoke = Mock()
    monkeypatch.setattr("app.service.agent.invoke", invoke)
    with pytest.raises(ValueError, match="provide a request"):
        run_agent(user_request)
    invoke.assert_not_called()


def test_run_agent_wraps_agent_failure(monkeypatch):
    monkeypatch.setattr(
        "app.service.agent.invoke", Mock(side_effect=RuntimeError("internal secret"))
    )

    with pytest.raises(ServiceError, match="request failed") as error:
        run_agent("find jobs")
    assert "internal secret" not in str(error.value)
