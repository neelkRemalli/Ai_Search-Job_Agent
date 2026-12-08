from unittest.mock import MagicMock, patch

from pydantic import SecretStr

from app.schemas import JobSearchResponse
from app.tools import _make_search_client, normalize_tavily_response, search_jobs


def settings():
    return MagicMock(
        tavily_api_key=SecretStr("test-key"),
        tavily_timeout_seconds=10.0,
        tavily_max_retries=2,
    )


def mock_search_session(response=None, error=None):
    session = MagicMock()
    session.__enter__.return_value = session
    if error is not None:
        session.post.side_effect = error
    else:
        session.post.return_value = response
    return session


def test_normalize_valid_results():
    normalized = normalize_tavily_response(
        {
            "results": [
                {
                    "title": "Engineer",
                    "url": "https://example.com/jobs/1",
                    "content": "Build Python services.",
                    "company": "Example Co",
                    "location": "Remote",
                    "required_skills": ["Python"],
                }
            ]
        }
    )
    assert isinstance(normalized, JobSearchResponse)
    assert normalized.jobs[0].model_dump() == {
        "title": "Engineer",
        "company": "Example Co",
        "location": "Remote",
        "url": "https://example.com/jobs/1",
        "description": "Build Python services.",
        "required_skills": ["Python"],
    }


def test_normalize_missing_optional_fields():
    normalized = normalize_tavily_response(
        {
            "results": [
                {
                    "title": "Engineer",
                    "url": "https://example.com",
                    "content": "Role details.",
                }
            ]
        }
    )
    job = normalized.jobs[0]
    assert job.company is None
    assert job.location is None
    assert job.required_skills == []


def test_normalize_skips_missing_or_invalid_required_fields():
    normalized = normalize_tavily_response(
        {
            "results": [
                {"title": "Engineer", "url": "https://example.com"},
                {"title": "", "url": "https://example.com/2", "content": "Details"},
                {"title": "Engineer", "url": 12, "content": "Details"},
            ]
        }
    )
    assert normalized.jobs == []


def test_normalize_deduplicates_urls():
    normalized = normalize_tavily_response(
        {
            "results": [
                {
                    "title": "Engineer",
                    "url": "https://example.com",
                    "content": "First",
                },
                {
                    "title": "Other title",
                    "url": "https://example.com",
                    "content": "Second",
                },
            ]
        }
    )
    assert len(normalized.jobs) == 1
    assert normalized.jobs[0].description == "First"


def test_normalize_empty_results():
    assert normalize_tavily_response({"results": []}).jobs == []


def test_search_success():
    response = MagicMock()
    response.json.return_value = {
        "results": [
            {
                "title": "Engineer",
                "url": "https://example.com",
                "content": "Role details.",
            }
        ]
    }
    session = mock_search_session(response=response)
    with patch("app.tools.get_settings", return_value=settings()), patch(
        "app.tools._make_search_client", return_value=session
    ):
        result = search_jobs.invoke({"query": "Python engineer"})

    assert "Engineer" in result
    session.post.assert_called_once_with(
        "https://api.tavily.com/search",
        headers={
            "Authorization": "Bearer test-key",
            "Content-Type": "application/json",
        },
        json={"query": "Python engineer", "max_results": 5},
        timeout=10.0,
        allow_redirects=False,
    )


def test_search_tavily_error_response_is_safe():
    response = MagicMock()
    response.json.return_value = {"error": "secret API key or provider detail"}
    session = mock_search_session(response=response)
    with patch("app.tools.get_settings", return_value=settings()), patch(
        "app.tools._make_search_client", return_value=session
    ):
        result = search_jobs.invoke({"query": "Python engineer"})

    assert "unavailable" in result
    assert "error" in result.lower()
    assert "secret API key" not in result
    assert "test-key" not in result


def test_search_successful_empty_results():
    response = MagicMock()
    response.json.return_value = {"results": []}
    session = mock_search_session(response=response)
    with patch("app.tools.get_settings", return_value=settings()), patch(
        "app.tools._make_search_client", return_value=session
    ):
        result = search_jobs.invoke({"query": "Python engineer"})

    assert result == '{"jobs":[]}'


def test_empty_search_query():
    assert "provide a job search query" in search_jobs.invoke({"query": "  "})


def test_search_failure_is_safe():
    session = mock_search_session(error=RuntimeError("secret detail"))
    with patch("app.tools.get_settings", return_value=settings()), patch(
        "app.tools._make_search_client", return_value=session
    ):
        result = search_jobs.invoke({"query": "Python engineer"})

    assert "unavailable" in result
    assert "secret detail" not in result
    assert "test-key" not in result


def test_search_retries_post_and_configures_a_timeout():
    with patch("app.tools.requests.Session") as session_factory:
        _make_search_client(max_retries=3)

    adapter = session_factory.return_value.mount.call_args.args[1]
    assert adapter.max_retries.total == 3
    assert "POST" in adapter.max_retries.allowed_methods
    assert 429 in adapter.max_retries.status_forcelist
