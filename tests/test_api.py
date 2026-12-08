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
    assert response.json() == {
        "message": "Welcome to the AI Job Research Agent",
        "docs": "/docs",
        "health": "/health",
    }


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
