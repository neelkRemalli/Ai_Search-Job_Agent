import logging
from typing import Any

from app.agent import agent

logger = logging.getLogger(__name__)


class ServiceError(Exception):
    """Raised when the agent service cannot complete a request."""


def run_agent_with_tool_results(user_request: str) -> tuple[str, list[str]]:
    """Return the final answer and serialized outputs from the job search tool."""

    cleaned_request = user_request.strip()
    if not cleaned_request:
        raise ValueError("Please provide a request.")

    try:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": cleaned_request}]}
        )
        messages: list[Any] = result["messages"]
        answer = messages[-1].content
        tool_results = [
            message.content
            for message in messages
            if getattr(message, "name", None) == "search_jobs"
            and isinstance(getattr(message, "content", None), str)
        ]
        return answer, tool_results

    except Exception as exc:
        logger.error("Agent invocation failed error_type=%s", type(exc).__name__)
        raise ServiceError(
            "The agent request failed. Please try again."
        ) from exc


def run_agent(user_request: str) -> str:
    """Invoke the agent and return its final answer."""

    answer, _tool_results = run_agent_with_tool_results(user_request)
    return answer
