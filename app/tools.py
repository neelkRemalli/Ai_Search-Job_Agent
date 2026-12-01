"""Tools available to the agent."""

from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from langchain_tavily._utilities import TavilySearchAPIWrapper

from app.config import get_settings


@tool("search_jobs")
def search_jobs(query: str) -> str:
    """Search the web for current job postings matching a query."""
    if not query or not query.strip():
        return "Please provide a non-empty job search query."

    try:
        settings = get_settings()
        wrapper = TavilySearchAPIWrapper(tavily_api_key=settings.tavily_api_key)
        search = TavilySearch(api_wrapper=wrapper, max_results=8, topic="general")
        results = search.invoke({"query": f"job postings {query.strip()}"})
        if not results:
            return "The search returned no job results."
        return str(results)
    except Exception:
        return "Job search is temporarily unavailable. Please try again later."
