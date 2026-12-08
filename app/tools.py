"""Job search tool with clear handling for unavailable search services."""

from langchain.tools import tool
from langchain_tavily import TavilySearch

from app.config import get_settings
from app.schemas import JobPosting, JobSearchResponse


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
        if url in seen_urls:
            continue
        try:
            job = JobPosting(
                title=title,
                url=url,
                description=description,
                company=result.get("company"),
                location=result.get("location"),
                required_skills=result.get("required_skills", []),
            )
        except (TypeError, ValueError):
            continue
        seen_urls.add(url)
        jobs.append(job)

    return JobSearchResponse(jobs=jobs)


def _make_search_client() -> TavilySearch:
    """Build the Tavily client when a search is requested."""

    settings = get_settings()
    return TavilySearch(
        max_results=5,
        tavily_api_key=settings.tavily_api_key.get_secret_value(),
    )


@tool
def search_jobs(query: str) -> str:
    """Search the web for job postings and explain service failures clearly."""

    cleaned_query = query.strip()
    if not cleaned_query:
        return "Please provide a job search query."

    try:
        response = _make_search_client().invoke({"query": cleaned_query})
    except Exception as exc:
        # Do not return credentials or a traceback to the caller. Search results
        # should never be invented when the upstream service is unavailable.
        error_name = type(exc).__name__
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
