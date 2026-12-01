import pytest
from pydantic import ValidationError

from app.schemas import JobPosting, JobSearchResponse


def test_job_response_validates():
    job = JobPosting(title="Engineer", company="Acme", location="Remote", url="https://example.com/jobs/1", description="Build systems", required_skills=["Python"])
    assert JobSearchResponse(jobs=[job]).jobs[0].required_skills == ["Python"]


def test_job_posting_rejects_invalid_data():
    with pytest.raises(ValidationError):
        JobPosting(title="", company="Acme", location="Remote", url="not a url", description="Build systems")
