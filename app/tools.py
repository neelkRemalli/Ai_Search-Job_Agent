"""Job search tool with clear handling for unavailable search services."""

import logging
import re
from datetime import date, datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from langchain.tools import tool

from app.config import get_settings
from app.schemas import JobPosting, JobSearchResponse

logger = logging.getLogger(__name__)
TAVILY_SEARCH_URL = "https://api.tavily.com/search"


def normalize_job_url(url: str) -> str:
    """Drop fragments and common tracking parameters for duplicate checks."""
    parsed = urlsplit(url.strip())
    query = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.casefold().startswith("utm_")
        and key.casefold() not in {"fbclid", "gclid", "dclid", "mc_cid", "mc_eid"}
    ]
    return urlunsplit((parsed.scheme.casefold(), parsed.netloc.casefold(), parsed.path, urlencode(query), ""))


def _job_identity(title: str, company: str | None) -> tuple[str, str]:
    clean = lambda value: re.sub(r"[^a-z0-9]+", " ", (value or "").casefold()).strip()
    return clean(title), clean(company)


def _source_remote_status(result: dict) -> str | None:
    explicit = result.get("remote_status")
    if isinstance(explicit, str) and explicit.casefold() in {"remote", "hybrid", "onsite", "on-site"}:
        return "onsite" if explicit.casefold() == "on-site" else explicit.casefold()

    def classify(text: str, *, location: bool = False) -> str | None:
        value = text.casefold()
        statuses = {
            "remote": bool(re.search(r"\bremote\b", value)),
            "hybrid": bool(re.search(r"\bhybrid\b", value)),
            "onsite": bool(re.search(r"\b(?:on[- ]site|onsite)\b", value)),
        }
        present = [status for status, found in statuses.items() if found]
        negated = re.search(
            r"\b(?:not|no|non)\s+(?:fully\s+)?(?:remote|hybrid|on[- ]site|onsite)\b|"
            r"\b(?:remote|hybrid)\s+(?:work\s+)?(?:is\s+)?(?:not|unavailable|prohibited)\b",
            value,
        )
        if negated or len(present) != 1:
            return None
        return present[0]

    location = result.get("location")
    if isinstance(location, str):
        if re.search(r"\b(?:remote|hybrid|on[- ]site|onsite)\b", location.casefold()):
            location_status = classify(location)
            content = result.get("content")
            if isinstance(content, str):
                content_lower = content.casefold()
                if re.search(
                    r"\b(?:not|no|non)\s+(?:fully\s+)?(?:remote|hybrid|on[- ]site|onsite)\b|"
                    r"\b(?:remote|hybrid)\s+(?:work\s+)?(?:is\s+)?(?:not|unavailable|prohibited)\b",
                    content_lower,
                ):
                    return None
                stated = re.search(
                    r"\b(?:role|position|job|work arrangement)\s+(?:is\s+)?(remote|hybrid|on[- ]site|onsite)\b|"
                    r"\b(remote|hybrid|on[- ]site|onsite)\s+(?:role|position|job)\b",
                    content_lower,
                )
                if stated:
                    stated_value = stated.group(1) or stated.group(2)
                    stated_status = "onsite" if stated_value in {"on-site", "onsite"} else stated_value
                    if location_status != stated_status:
                        return None
            return location_status
        status = classify(location, location=True)
        if status:
            return status
    content = result.get("content")
    if isinstance(content, str):
        return classify(content)
    return None


def _source_posted_date(result: dict) -> str | None:
    """Accept only calendar-valid ISO dates or ISO timestamps from date fields."""
    for key in ("posted_date", "published_date"):
        value = result.get(key)
        if not isinstance(value, str) or not value.strip():
            continue
        normalized = value.strip()
        try:
            return date.fromisoformat(normalized).isoformat()
        except ValueError:
            try:
                return datetime.fromisoformat(normalized.replace("Z", "+00:00")).date().isoformat()
            except ValueError:
                continue
    return None


def _is_tavily_error_response(response: object) -> bool:
    """Return whether Tavily returned its documented error-shaped payload."""

    return isinstance(response, dict) and "error" in response


def normalize_tavily_response(response: dict) -> JobSearchResponse:
    """Convert Tavily's response into validated job postings.

    Only fields explicitly supplied by Tavily are used; incomplete results are
    discarded instead of filling in guessed job details.
    """

    jobs: list[JobPosting] = []
    seen_urls: set[str] = set()
    seen_jobs: set[tuple[str, str]] = set()
    results = response.get("results", []) if isinstance(response, dict) else []
    if not isinstance(results, list):
        return JobSearchResponse(jobs=jobs)

    for result in results:
        if not isinstance(result, dict):
            continue
        title, url, description = (
            result.get("title"),
            result.get("url"),
            result.get("content"),
        )
        if not all(isinstance(value, str) and value.strip() for value in (title, url, description)):
            continue
        identity = _job_identity(title, result.get("company"))
        if normalize_job_url(url) in seen_urls or identity in seen_jobs:
            continue
        try:
            job = JobPosting(
                title=title,
                url=url,
                description=description,
                company=result.get("company"),
                location=result.get("location"),
                required_skills=result.get("required_skills", []),
                posted_date=_source_posted_date(result),
                remote_status=_source_remote_status(result),
            )
        except (TypeError, ValueError):
            continue
        seen_urls.add(normalize_job_url(url))
        seen_jobs.add(identity)
        jobs.append(job)

    return JobSearchResponse(jobs=jobs)


def _make_search_client(max_retries: int) -> requests.Session:
    """Build a Tavily HTTP session with bounded retries."""

    retry = Retry(
        total=max_retries,
        connect=max_retries,
        read=max_retries,
        status=max_retries,
        backoff_factor=0.25,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"POST"}),
        respect_retry_after_header=True,
        raise_on_status=False,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


@tool
def search_jobs(query: str) -> str:
    """Search the web for job postings and explain service failures clearly."""

    cleaned_query = query.strip()
    if not cleaned_query:
        return "Please provide a job search query."

    try:
        settings = get_settings()
        with _make_search_client(settings.tavily_max_retries) as client:
            response = client.post(
                TAVILY_SEARCH_URL,
                headers={
                    "Authorization": (
                        "Bearer " + settings.tavily_api_key.get_secret_value()
                    ),
                    "Content-Type": "application/json",
                },
                json={"query": cleaned_query, "max_results": 5},
                timeout=settings.tavily_timeout_seconds,
                allow_redirects=False,
            )
            response.raise_for_status()
            response = response.json()
    except Exception as exc:
        # Do not return credentials or a traceback to the caller. Search results
        # should never be invented when the upstream service is unavailable.
        error_name = type(exc).__name__
        logger.warning("Tavily request failed error_type=%s", error_name)
        return (
            "Job search is temporarily unavailable because the search service "
            f"could not be reached ({error_name}). Please try again later."
        )

    if _is_tavily_error_response(response):
        return (
            "Job search is temporarily unavailable because the search service "
            "returned an error. Please try again later."
        )

    return normalize_tavily_response(response).model_dump_json()
