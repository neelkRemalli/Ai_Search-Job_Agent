import asyncio
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.schemas import JobSearchRequest
from app.service import ServiceError, run_agent


class JobSearchAPIResponse(BaseModel):
    """The answer returned by the job search API."""

    answer: str


app = FastAPI()


@app.post("/jobs/search", response_model=JobSearchAPIResponse)
async def search_jobs(request: JobSearchRequest) -> JobSearchAPIResponse:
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
