import pytest
from pydantic import ValidationError

from app.schemas import JobPosting, JobSearchRequest, JobSearchResponse


def test_job_search_request_accepts_valid_query():
    request = JobSearchRequest(query="Python engineer")
    assert request.query == "Python engineer"


def test_job_search_request_rejects_empty_query():
    with pytest.raises(ValidationError):
        JobSearchRequest(query="")


def test_job_search_request_rejects_missing_query():
    with pytest.raises(ValidationError):
        JobSearchRequest()


def test_job_search_request_rejects_invalid_query_type():
    with pytest.raises(ValidationError):
        JobSearchRequest(query=123)


def valid_job(**overrides):
    values = {
        "title": "Engineer",
        "company": "Acme",
        "location": "Remote",
        "url": "https://example.com/jobs/1",
        "description": "Build systems",
        "required_skills": ["Python"],
        "posted_date": None,
        "remote_status": None,
    }
    values.update(overrides)
    return values


def test_job_search_response_validates():
    response = JobSearchResponse(jobs=[valid_job()])
    assert response.jobs[0].title == "Engineer"
    assert response.jobs[0].required_skills == ["Python"]


def test_job_posting_accepts_all_fields():
    job = JobPosting(**valid_job())
    assert job.model_dump() == valid_job()


def test_job_posting_defaults_missing_optional_fields():
    values = valid_job()
    values.pop("company")
    values.pop("location")

    job = JobPosting(**values)
    assert job.company is None
    assert job.location is None


def test_job_posting_defaults_missing_required_skills():
    values = valid_job()
    values.pop("required_skills")

    assert JobPosting(**values).required_skills == []


@pytest.mark.parametrize("field", ["title", "url", "description"])
def test_job_posting_requires_required_fields(field):
    values = valid_job()
    values.pop(field)

    with pytest.raises(ValidationError):
        JobPosting(**values)


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": 3},
        {"required_skills": "Python"},
        {"url": None},
    ],
)
def test_job_posting_rejects_invalid_data(overrides):
    with pytest.raises(ValidationError):
        JobPosting(**valid_job(**overrides))


def test_job_search_response_requires_jobs_list():
    with pytest.raises(ValidationError):
        JobSearchResponse(jobs="not a list")
