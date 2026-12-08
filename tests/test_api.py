import httpx
import pytest

from app.api import app
from app.service import ServiceError


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as test_client:
        yield test_client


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
async def test_search_jobs_rejects_empty_query_without_calling_agent(
    client, monkeypatch
):
    calls = []
    monkeypatch.setattr("app.api.run_agent", lambda query: calls.append(query))

    response = await client.post("/jobs/search", json={"query": ""})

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
