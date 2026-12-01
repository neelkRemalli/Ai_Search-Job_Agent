import pytest

from app.service import JobResearchService, ServiceError


class FakeAgent:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error

    def invoke(self, _):
        if self.error:
            raise self.error
        return self.result


def test_service_success():
    service = JobResearchService(FakeAgent({"messages": [{"content": "Found roles."}]}))
    assert service.ask("find jobs") == "Found roles."


def test_service_failure_is_safe():
    service = JobResearchService(FakeAgent(error=RuntimeError("internal secret")))
    with pytest.raises(ServiceError) as error:
        service.ask("find jobs")
    assert "internal secret" not in str(error.value)


@pytest.mark.parametrize("message", ["", "  "])
def test_empty_request_rejected(message):
    with pytest.raises(ValueError, match="enter a message"):
        JobResearchService(FakeAgent()).ask(message)
