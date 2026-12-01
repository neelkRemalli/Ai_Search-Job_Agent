"""LangChain agent setup."""

from langchain.agents import create_agent
from langchain_groq import ChatGroq

from app.config import get_settings
from app.tools import search_jobs

SYSTEM_PROMPT = (
    "You are a helpful job research assistant. Search the web when the user asks for job listings. "
    "For general questions, answer directly without searching. Report search failures honestly, "
    "and never invent job postings or claim an unsuccessful search succeeded."
)


def create_job_agent():
    """Build the configured job research agent."""
    settings = get_settings()
    model = ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key,
        temperature=0,
    )
    return create_agent(model, tools=[search_jobs], system_prompt=SYSTEM_PROMPT)
