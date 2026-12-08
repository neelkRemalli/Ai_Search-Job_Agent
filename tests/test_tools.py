from unittest.mock import MagicMock, patch

from pydantic import SecretStr

from app.schemas import JobSearchResponse
from app.tools import normalize_tavily_response, search_jobs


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
        {"results": [{"title": "Engineer", "url": "https://example.com", "content": "Role details."}]}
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
                {"title": "Engineer", "url": "https://example.com", "content": "First"},
                {"title": "Other title", "url": "https://example.com", "content": "Second"},
            ]
        }
    )
    assert len(normalized.jobs) == 1
    assert normalized.jobs[0].description == "First"


def test_normalize_empty_results():
    assert normalize_tavily_response({"results": []}).jobs == []


def test_search_success():
    fake = MagicMock()
    fake.invoke.return_value = {
        "results": [{"title": "Engineer", "url": "https://example.com", "content": "Role details."}]
    }
    with patch("app.tools.get_settings") as settings, patch("app.tools.TavilySearch", return_value=fake):
        settings.return_value.tavily_api_key = SecretStr("test-key")
        assert "Engineer" in search_jobs.invoke({"query": "Python engineer"})
    fake.invoke.assert_called_once_with({"query": "Python engineer"})


def test_search_tavily_error_response_is_safe():
    fake = MagicMock()
    fake.invoke.return_value = {"error": "secret API key or provider detail"}
    with patch("app.tools.get_settings") as settings, patch("app.tools.TavilySearch", return_value=fake):
        settings.return_value.tavily_api_key = SecretStr("test-key")
        result = search_jobs.invoke({"query": "Python engineer"})
    assert "unavailable" in result
    assert "error" in result.lower()
    assert "secret API key" not in result
    assert "test-key" not in result


def test_search_successful_empty_results():
    fake = MagicMock()
    fake.invoke.return_value = {"results": []}
    with patch("app.tools.get_settings") as settings, patch("app.tools.TavilySearch", return_value=fake):
        settings.return_value.tavily_api_key = SecretStr("test-key")
        result = search_jobs.invoke({"query": "Python engineer"})
    assert result == '{"jobs":[]}'


def test_empty_search_query():
    assert "provide a job search query" in search_jobs.invoke({"query": "  "})


def test_search_failure_is_safe():
    with patch("app.tools.get_settings") as settings, patch("app.tools.TavilySearch", side_effect=RuntimeError("secret detail")):
        settings.return_value.tavily_api_key = SecretStr("test-key")
        result = search_jobs.invoke({"query": "Python engineer"})
    assert "unavailable" in result
    assert "secret detail" not in result
