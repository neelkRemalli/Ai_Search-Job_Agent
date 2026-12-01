# AI Job Research Agent

A small job research assistant built with LangChain's `create_agent`, Groq, Tavily, Pydantic, and FastAPI. It can answer general questions and search the web for current job postings when asked.

## Features

- Groq-powered conversational agent with a Tavily job search tool.
- Terminal chat and a simple HTTP API.
- Validated configuration and API request models.
- Safe user-facing errors; tests use mocks and make no external API calls.

## Architecture

- `app/config.py` loads `.env` and validates API keys and model settings.
- `app/tools.py` defines the `search_jobs` Tavily tool.
- `app/schemas.py` contains job and HTTP request/response models.
- `app/agent.py` configures the LangChain agent and Groq chat model.
- `app/service.py` invokes the agent and translates failures into safe errors.
- `app/main.py` provides the terminal loop and FastAPI routes.
- `tests/` covers configuration, tools, schemas, service, and interfaces.

## Prerequisites

- Python 3.12 or newer.
- The project dependencies available in the active Python environment.
- Groq and Tavily API keys.

## Environment configuration

Copy `.env.example` to `.env`, then add your credentials:

```dotenv
GROQ_API_KEY=your_groq_api_key
TAVILY_API_KEY=your_tavily_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

`GROQ_MODEL` is optional and defaults to `openai/gpt-oss-20b`. The app reports missing required keys when the agent is first used.

## Run the terminal application

```bash
.venv/bin/python -m app.main
```

Type `exit` or `quit` to leave.

## Run the FastAPI application

```bash
.venv/bin/python -m uvicorn app.main:app --reload
```

### Endpoints

- `GET /health` returns `{"status":"ok"}`.
- `POST /chat` accepts a message and returns the agent response:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"Find remote Python engineer jobs"}'
```

Example response:

```json
{"response":"Here are some current listings..."}
```

## Run tests

```bash
.venv/bin/python -m pytest
```

Tests replace the model and search calls with mocks; they do not access external APIs.

## Security

Keep `.env` private. It is ignored by Git, and API keys are stored and validated as Pydantic `SecretStr` values. Never commit real credentials or include them in logs or issue reports.
