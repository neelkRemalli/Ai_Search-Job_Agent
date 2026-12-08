import httpx
import pytest

from app.api import app
from app.service import ServiceError


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(monkeypatch):
    monkeypatch.setenv("APP_API_KEY", "test-api-key")
    from app.api import ui_rate_limit_counts

    ui_rate_limit_counts.clear()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": "Bearer test-api-key"},
    ) as test_client:
        yield test_client


@pytest.mark.anyio
async def test_health_is_public_and_returns_request_id(client):
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-request-id"]


@pytest.mark.anyio
async def test_root_returns_welcome_and_endpoint_paths(client):
    response = await client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "AI Job Research Agent" in response.text
    assert "Find work that fits." in response.text
    assert 'id="query"' in response.text
    assert 'fetch("/ui/search"' in response.text
    assert "GROQ_API_KEY" not in response.text
    assert "TAVILY_API_KEY" not in response.text
    assert "APP_API_KEY" not in response.text
    assert ".textContent = value" in response.text
    assert ".innerHTML" not in response.text


@pytest.mark.anyio
async def test_ui_search_returns_job_cards_as_structured_json(client, monkeypatch):
    prompts = []
    monkeypatch.setattr(
        "app.api.run_agent_with_tool_results",
        lambda prompt: prompts.append(prompt)
        or (
            "I found a few promising positions.",
            ['{"jobs":[{"title":"Senior Engineer","company":"Example Co",'
             '"location":"Remote","url":"https://example.com/jobs/1",'
             '"description":"Build Python services.","required_skills":["Python"]},'
             '{"title":"Incomplete","url":"","description":"Role"}]}'],
        ),
    )

    client.headers.pop("Authorization")
    response = await client.post("/ui/search", json={"query": "Remote Python"})

    assert response.status_code == 200
    assert response.json() == {
        "jobs": [
            {
                "title": "Senior Engineer",
                "company": "Example Co",
                "location": "Remote",
                "url": "https://example.com/jobs/1",
                "description": "Build Python services.",
                "required_skills": ["Python"],
            }
        ],
        "message": "Some incomplete or invalid listings were omitted.",
    }
    assert "Remote Python" in prompts[0]


@pytest.mark.anyio
async def test_ui_search_validates_query_before_calling_agent(client, monkeypatch):
    calls = []
    monkeypatch.setattr(
        "app.api.run_agent_with_tool_results", lambda query: calls.append(query)
    )

    blank = await client.post("/ui/search", json={"query": "   "})
    too_long = await client.post("/ui/search", json={"query": "x" * 501})

    assert blank.status_code == 422
    assert too_long.status_code == 422
    assert calls == []


@pytest.mark.anyio
async def test_ui_search_hides_service_error_details(client, monkeypatch):
    def raise_service_error(_query):
        raise ServiceError("provider secret details")

    monkeypatch.setattr("app.api.run_agent_with_tool_results", raise_service_error)

    response = await client.post("/ui/search", json={"query": "Python engineer"})

    assert response.status_code == 502
    assert response.json() == {
        "detail": "The job search is temporarily unavailable. Please try again."
    }
    assert "provider secret details" not in response.text


@pytest.mark.anyio
async def test_ui_search_displays_safe_search_provider_failure(client, monkeypatch):
    provider_message = (
        "Job search is temporarily unavailable because the search service "
        "could not be reached (ConnectionError). Please try again later."
    )
    monkeypatch.setattr(
        "app.api.run_agent_with_tool_results",
        lambda _query: ("The search failed.", [provider_message]),
    )

    response = await client.post("/ui/search", json={"query": "Python engineer"})

    assert response.status_code == 200
    assert response.json() == {"jobs": [], "message": provider_message}


@pytest.mark.anyio
async def test_ui_search_hides_unexpected_error_details(client, monkeypatch):
    def raise_internal_error(_query):
        raise RuntimeError("internal secret")

    monkeypatch.setattr("app.api.run_agent_with_tool_results", raise_internal_error)

    response = await client.post("/ui/search", json={"query": "Python engineer"})

    assert response.status_code == 500
    assert response.json() == {
        "detail": "The job search could not be completed. Please try again."
    }
    assert "internal secret" not in response.text


@pytest.mark.anyio
async def test_ui_search_skips_unsafe_job_source_urls(client, monkeypatch):
    monkeypatch.setattr(
        "app.api.run_agent_with_tool_results",
        lambda _query: (
            "Here are the search results.",
            ['{"jobs":['
             '{"title":"Safe","url":"https://example.com/job","description":"Role"},'
             '{"title":"Unsafe","url":"javascript:alert(1)","description":"Role"}]}'],
        ),
    )

    response = await client.post("/ui/search", json={"query": "Python engineer"})

    assert response.status_code == 200
    assert [job["title"] for job in response.json()["jobs"]] == ["Safe"]
    assert response.json()["message"] == "Some incomplete or invalid listings were omitted."


@pytest.mark.anyio
async def test_ui_search_handles_malformed_tool_output_without_inventing_jobs(
    client, monkeypatch
):
    monkeypatch.setattr(
        "app.api.run_agent_with_tool_results",
        lambda _query: ("Model prose that claims roles were found.", ['{"jobs":[']),
    )

    response = await client.post("/ui/search", json={"query": "Python engineer"})

    assert response.status_code == 200
    assert response.json() == {
        "jobs": [],
        "message": "The search returned incomplete data. Please try another search.",
    }


@pytest.mark.anyio
async def test_ui_search_does_not_turn_model_prose_into_job_listings(client, monkeypatch):
    monkeypatch.setattr(
        "app.api.run_agent_with_tool_results",
        lambda _query: ('"jobs":[{"title":"Invented role"}]', []),
    )

    response = await client.post("/ui/search", json={"query": "Python engineer"})

    assert response.status_code == 200
    assert response.json() == {
        "jobs": [],
        "message": '"jobs":[{"title":"Invented role"}]',
    }


@pytest.mark.anyio
async def test_ui_search_limits_public_requests_per_client(client, monkeypatch):
    calls = []
    monkeypatch.setattr(
        "app.api.run_agent_with_tool_results",
        lambda query: calls.append(query) or ("No roles found.", ['{"jobs":[]}']),
    )

    responses = [
        await client.post("/ui/search", json={"query": f"Search {index}"})
        for index in range(6)
    ]

    assert [response.status_code for response in responses] == [200] * 5 + [429]
    assert responses[-1].headers["retry-after"]
    assert len(calls) == 5


@pytest.mark.anyio
async def test_ui_rate_limit_uses_validated_cloudflare_client_ip(client, monkeypatch):
    monkeypatch.setattr(
        "app.api.run_agent_with_tool_results",
        lambda _query: ("No roles found.", ['{"jobs":[]}']),
    )

    same_client = [
        await client.post(
            "/ui/search",
            json={"query": f"Search {index}"},
            headers={
                "CF-Connecting-IP": "203.0.113.7",
                "X-Forwarded-For": f"198.51.100.{index}",
            },
        )
        for index in range(6)
    ]
    different_client = await client.post(
        "/ui/search",
        json={"query": "Another client"},
        headers={"CF-Connecting-IP": "203.0.113.8"},
    )

    assert [response.status_code for response in same_client] == [200] * 5 + [429]
    assert different_client.status_code == 200


@pytest.mark.anyio
async def test_search_jobs_returns_answer_json(client, monkeypatch):
    calls = []
    monkeypatch.setattr(
        "app.api.run_agent", lambda query: calls.append(query) or "Found roles."
    )

    response = await client.post(
        "/jobs/search", json={"query": "Python engineer"}
    )

    assert response.status_code == 200
    assert response.json() == {"answer": "Found roles."}
    assert calls == ["Python engineer"]


@pytest.mark.anyio
@pytest.mark.parametrize("query", ["", "   "])
async def test_search_jobs_rejects_empty_query_without_calling_agent(
    client, monkeypatch, query
):
    calls = []
    monkeypatch.setattr("app.api.run_agent", lambda value: calls.append(value))

    response = await client.post("/jobs/search", json={"query": query})

    assert response.status_code == 422
    assert calls == []


@pytest.mark.anyio
async def test_search_jobs_rejects_missing_query(client, monkeypatch):
    calls = []
    monkeypatch.setattr("app.api.run_agent", lambda query: calls.append(query))

    response = await client.post("/jobs/search", json={})

    assert response.status_code == 422
    assert calls == []


@pytest.mark.anyio
async def test_search_jobs_requires_bearer_api_key(client, monkeypatch):
    calls = []
    monkeypatch.setattr("app.api.run_agent", lambda query: calls.append(query))

    response = await client.post(
        "/jobs/search",
        json={"query": "Python engineer"},
        headers={"Authorization": "Bearer wrong-key"},
    )

    assert response.status_code == 401
    assert calls == []


@pytest.mark.anyio
async def test_search_jobs_fails_closed_when_auth_is_unconfigured(
    client, monkeypatch
):
    monkeypatch.delenv("APP_API_KEY")

    response = await client.post(
        "/jobs/search", json={"query": "Python engineer"}
    )

    assert response.status_code == 503
    assert response.json() == {"detail": "API authentication is not configured."}


@pytest.mark.anyio
async def test_search_jobs_rate_limits_requests_per_client(client, monkeypatch):
    calls = []
    monkeypatch.setenv("APP_API_KEY", "rate-limit-test-key")
    monkeypatch.setenv("API_RATE_LIMIT_PER_MINUTE", "1")
    client.headers["Authorization"] = "Bearer rate-limit-test-key"
    monkeypatch.setattr(
        "app.api.run_agent", lambda query: calls.append(query) or "Found roles."
    )

    first = await client.post("/jobs/search", json={"query": "first query"})
    second = await client.post("/jobs/search", json={"query": "second query"})

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.headers["retry-after"]
    assert calls == ["first query"]


@pytest.mark.anyio
async def test_search_jobs_translates_service_error(client, monkeypatch):
    def raise_service_error(_query):
        raise ServiceError("internal service detail")

    monkeypatch.setattr("app.api.run_agent", raise_service_error)

    response = await client.post(
        "/jobs/search", json={"query": "Python engineer"}
    )

    assert response.status_code == 502
    assert response.json() == {
        "detail": "The job search could not be completed. Please try again."
    }
    assert "internal service detail" not in response.text


@pytest.mark.anyio
async def test_search_jobs_hides_unexpected_exception_details(client, monkeypatch):
    def raise_internal_error(_query):
        raise RuntimeError("internal secret")

    monkeypatch.setattr("app.api.run_agent", raise_internal_error)

    response = await client.post(
        "/jobs/search", json={"query": "Python engineer"}
    )

    assert response.status_code == 500
    assert response.json() == {"detail": "An internal error occurred."}
    assert "internal secret" not in response.text
