from fastapi import HTTPException
from pydantic import ValidationError

from app import main
from app.schemas import ChatRequest, ChatResponse
from app.service import ServiceError


def test_terminal_exit(monkeypatch, capsys):
    inputs = iter(["exit"])
    monkeypatch.setattr("builtins.input", lambda _="": next(inputs))
    main.run_terminal()
    assert "Goodbye" in capsys.readouterr().out


def test_terminal_continues_after_recoverable_error(monkeypatch, capsys):
    inputs = iter(["question", "quit"])
    monkeypatch.setattr("builtins.input", lambda _="": next(inputs))
    monkeypatch.setattr(main.service, "ask", lambda _: (_ for _ in ()).throw(ServiceError("try later")))
    main.run_terminal()
    assert "try later" in capsys.readouterr().out


def test_api_health_endpoint():
    assert main.health() == {"status": "ok"}
    assert any(route.path == "/health" and "GET" in route.methods for route in main.app.routes)


def test_api_chat_endpoint(monkeypatch):
    monkeypatch.setattr(main.service, "ask", lambda message: f"Answer: {message}")
    response = main.chat(ChatRequest(message="hello"))
    assert isinstance(response, ChatResponse)
    assert response.response == "Answer: hello"
    assert any(route.path == "/chat" and "POST" in route.methods for route in main.app.routes)


def test_api_chat_service_error(monkeypatch):
    monkeypatch.setattr(main.service, "ask", lambda _: (_ for _ in ()).throw(ServiceError("safe failure")))
    try:
        main.chat(ChatRequest(message="hello"))
    except HTTPException as error:
        assert error.status_code == 503
        assert error.detail == "safe failure"
    else:
        raise AssertionError("Expected service failure to become HTTP 503")


def test_api_chat_request_validation():
    try:
        ChatRequest(message="")
    except ValidationError:
        pass
    else:
        raise AssertionError("Expected an empty message to fail request validation")
