"""Independent review implementation of the job research agent."""

from langchain.agents import create_agent
from langchain_groq import ChatGroq

from app.config import get_settings
from app.tools import search_jobs

SYSTEM_PROMPT = """
You are an AI job research assistant.

When the user asks to find jobs, use the search_jobs tool and base your response
on its results. Do not invent postings or claim a search succeeded if the tool
reports a failure. When the user asks a general question that does not require
job listings, answer directly without searching.
"""


def create_job_agent():
    """Build the configured Groq agent with the project's job search tool."""
    settings = get_settings()
    model = ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key.get_secret_value(),
        timeout=settings.groq_timeout_seconds,
        max_retries=settings.groq_max_retries,
    )
    return create_agent(
        model=model,
        tools=[search_jobs],
        system_prompt=SYSTEM_PROMPT,
    )


agent = create_job_agent()
