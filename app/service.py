import logging

from app.agent import agent

logger = logging.getLogger(__name__)


class ServiceError(Exception):
    """Raised when the agent service cannot complete a request."""


def run_agent(user_request: str) -> str:
    """Invoke the agent and return its final answer."""

    # Reject empty requests before invoking the agent.
    cleaned_request = user_request.strip()
    if not cleaned_request:
        raise ValueError("Please provide a request.")

    try:
        # Send the user's request to the LangChain agent.
        result = agent.invoke(
            {"messages": [{"role": "user", "content": cleaned_request}]}
        )

        # Extract the final message from the returned agent state.
        answer = result["messages"][-1].content

        # Return the agent's answer.
        return answer

    except Exception as exc:
        # Hide internal failures behind a safe service-level error.
        logger.error("Agent invocation failed error_type=%s", type(exc).__name__)
        raise ServiceError(
            "The agent request failed. Please try again."
        ) from exc
