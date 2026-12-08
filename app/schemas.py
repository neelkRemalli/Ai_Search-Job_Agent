from pydantic import BaseModel, Field, field_validator


class JobSearchRequest(BaseModel):
    """A job search request submitted by a user."""

    query: str = Field(min_length=1)

    @field_validator("query", mode="before")
    @classmethod
    def trim_query(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class JobPosting(BaseModel):
    """A job posting returned by a job search."""

    title: str
    company: str | None = None
    location: str | None = None
    url: str
    description: str
    required_skills: list[str] = Field(default_factory=list)
    posted_date: str | None = None
    remote_status: str | None = None


class JobSearchResponse(BaseModel):
    """The jobs found in a search response."""

    jobs: list[JobPosting]
