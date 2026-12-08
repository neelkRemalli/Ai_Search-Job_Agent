"""Authenticated FastAPI interface for the job research agent."""

import asyncio
import hashlib
import logging
import secrets
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from math import ceil

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.config import get_settings
from app.schemas import JobSearchRequest
from app.service import ServiceError, run_agent

logger = logging.getLogger("app.api")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
bearer_scheme = HTTPBearer(auto_error=False)
rate_limit_lock = threading.Lock()
rate_limit_counts: dict[tuple[str, int], int] = {}
RATE_LIMIT_WINDOW_SECONDS = 60


class JobSearchAPIResponse(BaseModel):
    """The answer returned by the job search API."""

    answer: str


app = FastAPI(title="AI Job Research Agent")


async def require_api_key(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> None:
    """Require the configured API key using constant-time comparison."""

    configured_key = get_settings().app_api_key
    if configured_key is None or not configured_key.get_secret_value():
        raise HTTPException(
            status_code=503,
            detail="API authentication is not configured.",
        )

    if credentials is None or not secrets.compare_digest(
        credentials.credentials.encode("utf-8"),
        configured_key.get_secret_value().encode("utf-8"),
    ):
        raise HTTPException(
            status_code=401,
            detail="A valid bearer token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    now = time.monotonic()
    window = int(now // RATE_LIMIT_WINDOW_SECONDS)
    principal = hashlib.sha256(
        configured_key.get_secret_value().encode("utf-8")
    ).hexdigest()
    key = (principal, window)

    with rate_limit_lock:
        expired = [entry for entry in rate_limit_counts if entry[1] < window]
        for entry in expired:
            del rate_limit_counts[entry]

        request_count = rate_limit_counts.get(key, 0)
        if request_count >= get_settings().api_rate_limit_per_minute:
            retry_after = max(
                1, ceil(RATE_LIMIT_WINDOW_SECONDS - now % RATE_LIMIT_WINDOW_SECONDS)
            )
            raise HTTPException(
                status_code=429,
                detail="Request rate limit exceeded.",
                headers={"Retry-After": str(retry_after)},
            )
        rate_limit_counts[key] = request_count + 1


@app.middleware("http")
async def track_requests(request: Request, call_next):
    """Add request IDs and safe request logs without recording user content."""

    request_id = uuid.uuid4().hex
    started = time.monotonic()
    response = None

    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response
    except Exception as exc:
        logger.error(
            "Request failed request_id=%s error_type=%s",
            request_id,
            type(exc).__name__,
        )
        raise
    finally:
        status_code = response.status_code if response is not None else 500
        logger.info(
            "HTTP request completed request_id=%s method=%s path=%s status=%s duration_ms=%.2f",
            request_id,
            request.method,
            request.url.path,
            status_code,
            (time.monotonic() - started) * 1000,
        )


@app.get("/health")
async def health() -> dict[str, str]:
    """Return liveness without calling external providers."""

    return {"status": "ok"}


@app.get("/")
async def root() -> dict[str, str]:
    """Return a welcome message and links to the API documentation and health check."""

    return {
        "message": "Welcome to the AI Job Research Agent",
        "docs": "/docs",
        "health": "/health",
    }


@app.post("/jobs/search", response_model=JobSearchAPIResponse)
async def search_jobs(
    request: JobSearchRequest,
    _credentials: None = Depends(require_api_key),
) -> JobSearchAPIResponse:
    """Search for jobs matching the user's query."""

    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            answer = await asyncio.get_running_loop().run_in_executor(
                executor, run_agent, request.query
            )
    except ServiceError as exc:
        raise HTTPException(
            status_code=502,
            detail="The job search could not be completed. Please try again.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="An internal error occurred.",
        ) from exc

    return JobSearchAPIResponse(answer=answer)
