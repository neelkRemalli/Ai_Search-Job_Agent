"""Validated request and response models used by the API."""

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class JobPosting(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1)
    company: str = Field(min_length=1)
    location: str = Field(min_length=1)
    url: HttpUrl
    description: str = Field(min_length=1)
    required_skills: list[str] = Field(default_factory=list)


class JobSearchResponse(BaseModel):
    jobs: list[JobPosting]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)


class ChatResponse(BaseModel):
    response: str
