"""Application service for invoking the job research agent."""

from app.agent import create_job_agent


class ServiceError(RuntimeError):
    """Safe error suitable for displaying to an application user."""


class JobResearchService:
    def __init__(self, agent=None):
        self._agent = agent

    def _get_agent(self):
        if self._agent is None:
            self._agent = create_job_agent()
        return self._agent

    def ask(self, message: str) -> str:
        if not message or not message.strip():
            raise ValueError("Please enter a message.")
        try:
            result = self._get_agent().invoke({"messages": [{"role": "user", "content": message.strip()}]})
            messages = result.get("messages", [])
            if not messages:
                raise ValueError("Agent returned no response")
            final_message = messages[-1]
            response = (
                final_message.get("content")
                if isinstance(final_message, dict)
                else getattr(final_message, "content", None)
            )
            if not isinstance(response, str) or not response.strip():
                raise ValueError("Agent returned an empty response")
            return response.strip()
        except ValueError as exc:
            if str(exc) == "Please enter a message.":
                raise
            raise ServiceError("The agent could not produce a response. Please try again.") from None
        except Exception:
            raise ServiceError("The request could not be completed. Please try again later.") from None
