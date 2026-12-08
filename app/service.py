import logging
import json
import re
from urllib.parse import urlsplit
from typing import Any

from app.agent import agent

logger = logging.getLogger(__name__)


def requested_result_count(request: str) -> int:
    """Read an explicit listing count without treating experience as a count."""
    quantity = r"(10|[1-9]|ten|nine|eight|seven|six|five|four|three|two|one)"
    values = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    }
    patterns = (
        rf"\b{quantity}(?:\s+(?!years?\b|experience\b)[a-z-]+){{0,3}}\s+(?:job\s+)?(?:listings|jobs|roles|positions)\b",
    )
    for pattern in patterns:
        match = re.search(pattern, request, flags=re.IGNORECASE)
        if match:
            token = match.group(1).casefold()
            return values.get(token, int(token) if token.isdigit() else 5)
    return 5


def _limit_tool_results(tool_results: list[str], limit: int) -> list[str]:
    """Keep only the first unique source postings across all tool calls."""
    from app.tools import normalize_job_url, _job_identity

    seen_urls: set[str] = set()
    seen_jobs: set[tuple[str, str]] = set()
    result: list[str] = []
    remaining = limit
    for raw in tool_results:
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            result.append(raw)
            continue
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            result.append(raw)
            continue
        current: list[dict] = []
        modified = False
        for job in payload["jobs"]:
            if not isinstance(job, dict):
                current.append(job)
                continue
            url = job.get("url")
            title = job.get("title")
            description = job.get("description")
            parsed_url = urlsplit(url) if isinstance(url, str) else None
            if (
                not isinstance(title, str) or not title.strip()
                or not isinstance(description, str) or not description.strip()
                or parsed_url is None
                or parsed_url.scheme not in {"http", "https"}
                or not parsed_url.hostname
            ):
                current.append(job)
                continue
            identity = _job_identity(title, job.get("company"))
            normalized_url = normalize_job_url(url)
            if normalized_url in seen_urls or identity in seen_jobs:
                modified = True
                continue
            seen_urls.add(normalized_url)
            seen_jobs.add(identity)
            if remaining > 0:
                current.append(job)
                remaining -= 1
            else:
                modified = True
        result.append(
            json.dumps({"jobs": current}, separators=(",", ":")) if modified else raw
        )
    return result


class ServiceError(Exception):
    """Raised when the agent service cannot complete a request."""


def run_agent_with_tool_results(user_request: str) -> tuple[str, list[str]]:
    """Return the final answer and serialized outputs from the job search tool."""

    cleaned_request = user_request.strip()
    if not cleaned_request:
        raise ValueError("Please provide a request.")

    try:
        count = requested_result_count(cleaned_request)
        agent_request = (
            f"{cleaned_request}\nReturn no more than {count} distinct job listings. "
            "Do not invent listings to reach that count."
        )
        result = agent.invoke(
            {"messages": [{"role": "user", "content": agent_request}]}
        )
        messages: list[Any] = result["messages"]
        answer = messages[-1].content
        tool_results = [
            message.content
            for message in messages
            if getattr(message, "name", None) == "search_jobs"
            and isinstance(getattr(message, "content", None), str)
        ]
        return answer, _limit_tool_results(tool_results, count)

    except Exception as exc:
        logger.error("Agent invocation failed error_type=%s", type(exc).__name__)
        raise ServiceError(
            "The agent request failed. Please try again."
        ) from exc


def run_agent(user_request: str) -> str:
    """Invoke the agent and return its final answer."""

    answer, _tool_results = run_agent_with_tool_results(user_request)
    return answer
