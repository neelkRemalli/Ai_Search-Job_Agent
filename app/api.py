"""Authenticated FastAPI interface for the job research agent."""

import asyncio
import hashlib
import ipaddress
import json
import logging
import secrets
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.config import get_settings
from app.schemas import JobPosting, JobSearchRequest
from app.service import ServiceError, run_agent, run_agent_with_tool_results
from app.service import requested_result_count
from app.tools import normalize_job_url, _job_identity

logger = logging.getLogger("app.api")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
bearer_scheme = HTTPBearer(auto_error=False)
rate_limit_lock = threading.Lock()
rate_limit_counts: dict[tuple[str, int], int] = {}
RATE_LIMIT_WINDOW_SECONDS = 60
ui_rate_limit_lock = threading.Lock()
ui_rate_limit_counts: dict[tuple[str, int], int] = {}
UI_RATE_LIMIT_PER_MINUTE = 5
UI_PAGE = Path(__file__).parent / "templates" / "index.html"


class JobSearchAPIResponse(BaseModel):
    """The answer returned by the job search API."""

    answer: str


class UISearchResponse(BaseModel):
    """Structured search results rendered by the public web interface."""

    jobs: list[JobPosting]
    message: str | None = None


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


@app.get("/", response_class=HTMLResponse)
async def root() -> HTMLResponse:
    """Serve the same-origin job research interface."""

    return HTMLResponse(UI_PAGE.read_text(encoding="utf-8"))


def _parse_ui_results(
    tool_results: list[str], final_answer: str, limit: int = 5
) -> UISearchResponse:
    """Read validated listings from the actual search tool output, not model prose."""

    jobs: list[JobPosting] = []
    seen_urls: set[str] = set()
    seen_jobs: set[tuple[str, str]] = set()
    skipped_postings = False
    saw_job_payload = False
    messages: list[str] = []

    for tool_result in tool_results:
        try:
            payload = json.loads(tool_result)
        except (TypeError, ValueError):
            if tool_result.lstrip().startswith(("{", "[", "```")):
                messages.append(
                    "The search returned incomplete data. Please try another search."
                )
            else:
                messages.append(tool_result)
            continue

        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            messages.append(
                "The search returned incomplete data. Please try another search."
            )
            continue

        saw_job_payload = True
        for item in payload["jobs"]:
            try:
                job = JobPosting.model_validate(item)
                if not job.title.strip() or not job.description.strip():
                    skipped_postings = True
                    continue
                parsed_url = urlsplit(job.url)
                if (
                    parsed_url.scheme not in {"http", "https"}
                    or not parsed_url.hostname
                    or parsed_url.username is not None
                    or parsed_url.password is not None
                ):
                    skipped_postings = True
                    continue
                try:
                    parsed_url.port
                except ValueError:
                    skipped_postings = True
                    continue
                identity = _job_identity(job.title, job.company)
                normalized_url = normalize_job_url(job.url)
                if normalized_url in seen_urls or identity in seen_jobs:
                    continue
                seen_urls.add(normalized_url)
                seen_jobs.add(identity)
                if len(jobs) < limit:
                    jobs.append(job)
            except (TypeError, ValueError):
                skipped_postings = True

    if saw_job_payload:
        message = (
            "Some incomplete or invalid listings were omitted."
            if skipped_postings
            else None
        )
        return UISearchResponse(jobs=jobs, message=message)

    message = next((item for item in messages if item), final_answer)
    return UISearchResponse(jobs=[], message=message or None)


def _ui_client_ip(request: Request) -> str:
    """Use Cloudflare's edge supplied client IP on Render, with peer fallback.

    Render routes public traffic through its edge and Cloudflare overwrites
    CF-Connecting-IP there. X-Forwarded-For is deliberately ignored because it
    can contain a client-supplied prefix.
    """

    forwarded_ip = request.headers.get("cf-connecting-ip", "").strip()
    try:
        return str(ipaddress.ip_address(forwarded_ip))
    except ValueError:
        return request.client.host if request.client else "unknown"


def _enforce_ui_rate_limit(request: Request) -> None:
    """Limit public browser searches per client address in each minute."""

    now = time.monotonic()
    window = int(now // RATE_LIMIT_WINDOW_SECONDS)
    key = (_ui_client_ip(request), window)
    with ui_rate_limit_lock:
        expired = [entry for entry in ui_rate_limit_counts if entry[1] < window]
        for entry in expired:
            del ui_rate_limit_counts[entry]
        count = ui_rate_limit_counts.get(key, 0)
        if count >= UI_RATE_LIMIT_PER_MINUTE:
            retry_after = max(
                1, ceil(RATE_LIMIT_WINDOW_SECONDS - now % RATE_LIMIT_WINDOW_SECONDS)
            )
            raise HTTPException(
                status_code=429,
                detail="Too many searches. Please wait a minute and try again.",
                headers={"Retry-After": str(retry_after)},
            )
        ui_rate_limit_counts[key] = count + 1


@app.post("/ui/search", response_model=UISearchResponse, response_model_exclude_none=True)
async def ui_search(
    request: JobSearchRequest, http_request: Request
) -> UISearchResponse:
    """Search for jobs for the public same-origin web interface."""

    if len(request.query) > 500:
        raise HTTPException(
            status_code=422,
            detail="Search queries must be 500 characters or fewer.",
        )
    _enforce_ui_rate_limit(http_request)
    prompt = f"Find current job postings that match this request: {request.query}"
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            answer, tool_results = await asyncio.get_running_loop().run_in_executor(
                executor, run_agent_with_tool_results, prompt
            )
    except ServiceError as exc:
        raise HTTPException(
            status_code=502,
            detail="The job search is temporarily unavailable. Please try again.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="The job search could not be completed. Please try again.",
        ) from exc
    return _parse_ui_results(tool_results, answer, requested_result_count(request.query))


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
