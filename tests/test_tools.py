from unittest.mock import MagicMock, patch

from app.tools import search_jobs


def test_search_success():
    fake = MagicMock()
    fake.invoke.return_value = [{"title": "Engineer", "url": "https://example.com"}]
    with patch("app.tools.get_settings") as settings, patch("app.tools.TavilySearch", return_value=fake):
        settings.return_value.tavily_api_key = "test-key"
        assert "Engineer" in search_jobs.invoke({"query": "Python engineer"})
    fake.invoke.assert_called_once()


def test_empty_search_query():
    assert "non-empty" in search_jobs.invoke({"query": "  "})


def test_search_failure_is_safe():
    with patch("app.tools.get_settings") as settings, patch("app.tools.TavilySearch", side_effect=RuntimeError("secret detail")):
        settings.return_value.tavily_api_key = "test-key"
        result = search_jobs.invoke({"query": "Python engineer"})
    assert "unavailable" in result
    assert "secret detail" not in result
