from app import main
from app.service import ServiceError


def test_terminal_exit(monkeypatch, capsys):
    inputs = iter(["exit"])
    monkeypatch.setattr("builtins.input", lambda _="": next(inputs))

    main.main()

    output = capsys.readouterr().out
    assert "AI Job Research Agent" in output
    assert "Goodbye!" in output


def test_terminal_processes_request_and_skips_blank(monkeypatch, capsys):
    inputs = iter(["  ", "find jobs", "quit"])
    calls = []
    monkeypatch.setattr("builtins.input", lambda _="": next(inputs))
    monkeypatch.setattr(main, "run_agent", lambda request: calls.append(request) or "Found roles.")

    main.main()

    assert calls == ["find jobs"]
    assert "Agent: Found roles." in capsys.readouterr().out


def test_terminal_displays_service_error_and_continues(monkeypatch, capsys):
    inputs = iter(["find jobs", "quit"])
    monkeypatch.setattr("builtins.input", lambda _="": next(inputs))
    monkeypatch.setattr(
        main,
        "run_agent",
        lambda _: (_ for _ in ()).throw(ServiceError("try later")),
    )

    main.main()

    output = capsys.readouterr().out
    assert "Error: try later" in output
    assert "Goodbye!" in output


def test_terminal_handles_eof(monkeypatch, capsys):
    def raise_eof(_=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", raise_eof)

    main.main()

    assert "Goodbye!" in capsys.readouterr().out
