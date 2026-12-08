# AI Job Research Agent

A small FastAPI service and terminal application that answer questions and search
for current job listings with a Groq-powered LangChain agent and Tavily.

## Features

- FastAPI endpoint protected by a Bearer API key.
- Per-API-key request limit, request IDs, and request logs that omit prompts and
  credentials.
- Groq and Tavily calls use configurable timeouts and bounded retries.
- Terminal interface for local use.
- Docker image and Render Blueprint for public hosting.
- Tests mock the agent and provider calls; they do not make live API requests.

## Architecture

```text
HTTP request ──> FastAPI auth/rate limit ──> service ──> LangChain agent
                                                   ├── Groq model
                                                   └── Tavily search tool
```

- `app/api.py` exposes health and authenticated job-search endpoints.
- `app/config.py` validates environment settings and wraps keys in `SecretStr`.
- `app/agent.py` configures the Groq model and job-search tool.
- `app/service.py` invokes the agent and translates provider failures.
- `app/tools.py` calls Tavily, normalizes results, and applies provider timeouts
  and retries.
- `app/main.py` is the terminal entry point.
- `tests/` covers validation, service behavior, provider failures, and real HTTP
  requests through an in-process ASGI transport.

## Requirements and local setup

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- Groq and Tavily API keys

Install the exact locked dependencies:

```bash
uv sync --locked --all-extras
```

Create a private `.env` from the example and set the provider keys:

```bash
cp .env.example .env
```

Generate an API key for HTTP access and put it in `APP_API_KEY` in `.env`:

```bash
uv run python -c 'import secrets; print(secrets.token_urlsafe(32))'
```

Never commit `.env` or put real credentials in `.env.example`. `.env` is ignored
by Git and Docker.

## Configuration

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `GROQ_API_KEY` | Yes | — | Groq model credential |
| `TAVILY_API_KEY` | Yes | — | Tavily search credential |
| `APP_API_KEY` | For API requests | — | Expected Bearer token; API requests fail closed when unset |
| `GROQ_MODEL` | No | `openai/gpt-oss-20b` | Groq model name |
| `GROQ_TIMEOUT_SECONDS` | No | `30` | Timeout per Groq request |
| `GROQ_MAX_RETRIES` | No | `2` | Groq client retries, maximum `5` |
| `TAVILY_TIMEOUT_SECONDS` | No | `10` | Timeout per Tavily HTTP attempt |
| `TAVILY_MAX_RETRIES` | No | `2` | Tavily retries for connection, timeout, rate-limit, and server errors; maximum `5` |
| `API_RATE_LIMIT_PER_MINUTE` | No | `30` | Requests per minute per API key, maximum `600` |

The settings validator rejects non-positive timeouts, out-of-range retry counts,
and invalid rate limits. Secret values are not included in settings representations
or application logs.

## Run locally

Terminal mode:

```bash
uv run python -m app.main
```

HTTP API:

```bash
uv run uvicorn app.api:app --host 127.0.0.1 --port 8000
```

`GET /health` is an unauthenticated liveness check and does not contact providers.
`POST /jobs/search` requires `Authorization: Bearer $APP_API_KEY`:

```bash
curl http://127.0.0.1:8000/jobs/search \
  -H "Authorization: Bearer $APP_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"query":"remote Python engineer jobs"}'
```

Successful response:

```json
{"answer":"..."}
```

The API returns `401` for missing or invalid credentials, `422` for an invalid
request, `429` when the configured limit is exceeded, `502` for a service error,
and a generic `500` for other failures. Responses include an `X-Request-ID` for
support and log correlation. `/docs` provides the OpenAPI interface.

The rate limiter is in memory and applies per API key within one process. The
included deployment runs one instance. If the service is later scaled across
multiple processes or instances, move the limit store to a shared service.

## Tests and CI

Run the test suite:

```bash
uv run --locked pytest -q
```

GitHub Actions runs tests and builds the Docker image on pushes to `main` and
pull requests. CI uses dummy credentials and mocked provider calls. Dependency
versions and hashes are recorded in `uv.lock`; update it with `uv lock`, then
verify using `uv sync --locked --all-extras`.

## Docker

Build and run locally (the `.env` file stays on the host):

```bash
docker build -t ai-search-job-agent .
docker run --rm --env-file .env -p 8000:8000 ai-search-job-agent
```

The image uses Python 3.12, installs the frozen lockfile, runs as a non-root
user, listens on the injected `PORT` (default `8000`), and has a `/health`
container check. It starts one Uvicorn worker so the in-memory request limit is
consistent within the service.

## Public deployment on Render

The repository includes `render.yaml` for a single Docker web service on Render's
`0.5c-512mb` Starter compute plan (currently about $7/month; confirm current
[Render pricing](https://render.com/pricing) before creating it). Provider usage
is billed separately by Groq and Tavily. Render's Free service sleeps when idle,
has a cold start, and is intended for previews rather than production.

To deploy:

1. Sign in to Render and connect the GitHub repository
   `neelkRemalli/Ai_Search-Job_Agent`.
2. Create a Blueprint from the repository's `render.yaml` on `main`.
3. Enter your Groq and Tavily API keys when Render prompts for the `sync: false`
   values. Render generates `APP_API_KEY` for the service.
4. Wait for the build, CI check, and `/health` check to pass. Render then provides
   the public `onrender.com` URL.
5. Copy the generated `APP_API_KEY` from the Render environment settings and use
   it as a Bearer token when calling `POST /jobs/search`.

Do not add provider credentials or `APP_API_KEY` to the Blueprint, GitHub, Docker
image, or repository. The Render Blueprint is configured to deploy after GitHub
checks pass.

## Security and operational limits

- HTTPS is provided by the hosting platform. Keep API keys in environment
  variables or a hosting provider's secret manager.
- `/health` is intentionally public and does not reveal configuration.
- Request logs contain only request ID, method, path, status, duration, and safe
  exception type names. They do not contain prompts, authorization headers, or
  provider error text.
- The rate limiter is process-local and resets when the process restarts.
- The free Render plan sleeps and is not configured here; the paid Starter plan
  has a recurring hosting cost. Groq and Tavily may also incur usage charges.
