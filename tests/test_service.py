from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.service import ServiceError, run_agent, run_agent_with_tool_results
from app.service import requested_result_count


@pytest.mark.parametrize(
    ("user_request", "expected"),
    [
        ("Find 3 jobs", 3),
        ("Find 3 Python jobs", 3),
        ("Find three jobs", 3),
        ("I need 7 listings", 7),
        ("Show ten roles", 10),
        ("Find jobs requiring 3 years of experience", 5),
        ("Search for 8 years of experience", 5),
        ("Find jobs", 5),
    ],
)
def test_requested_result_count_wording(user_request, expected):
    assert requested_result_count(user_request) == expected


def test_run_agent_returns_final_answer(monkeypatch):
    invoke = Mock(return_value={"messages": [SimpleNamespace(content="Found roles.")]})
    monkeypatch.setattr("app.service.agent.invoke", invoke)

    assert run_agent("  find jobs  ") == "Found roles."
    assert "find jobs" in invoke.call_args.args[0]["messages"][0]["content"]
    assert "no more than 5" in invoke.call_args.args[0]["messages"][0]["content"]


def test_run_agent_with_tool_results_keeps_actual_search_output(monkeypatch):
    invoke = Mock(
        return_value={
            "messages": [
                SimpleNamespace(content="Searching..."),
                SimpleNamespace(
                    name="search_jobs",
                    content='{"jobs":[{"title":"Engineer"}]}',
                ),
                SimpleNamespace(content="I found a few roles."),
            ]
        }
    )
    monkeypatch.setattr("app.service.agent.invoke", invoke)

    answer, tool_results = run_agent_with_tool_results("find jobs")

    assert answer == "I found a few roles."
    assert tool_results == ['{"jobs":[{"title":"Engineer"}]}']


def test_requested_count_caps_results_across_multiple_tool_calls(monkeypatch):
    invoke = Mock(return_value={"messages": [
        SimpleNamespace(name="search_jobs", content='{"jobs":['
            '{"title":"One","company":"A","url":"https://jobs.test/1","description":"Role"},'
            '{"title":"Two","company":"A","url":"https://jobs.test/2","description":"Role"}]}'),
        SimpleNamespace(name="search_jobs", content='{"jobs":['
            '{"title":"Three","company":"A","url":"https://jobs.test/3","description":"Role"},'
            '{"title":"Four","company":"A","url":"https://jobs.test/4","description":"Role"}]}'),
        SimpleNamespace(content="Found roles."),
    ]})
    monkeypatch.setattr("app.service.agent.invoke", invoke)
    _answer, results = run_agent_with_tool_results("Find 3 Python jobs")
    import json
    assert sum(len(json.loads(result)["jobs"]) for result in results) == 3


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
