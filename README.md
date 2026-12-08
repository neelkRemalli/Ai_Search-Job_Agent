# AI Job Research Agent

AI Job Research Agent is a web application and API for researching job opportunities from natural-language requests. It combines a LangChain agent, a Groq-hosted language model, and Tavily web search to find and organize public job listing information. The project demonstrates how an AI agent can interpret a user's search intent, retrieve relevant web results through a tool, and return structured, validated information for further review.

The project addresses the time-consuming first pass of job research: translating a broad role, skill, or location preference into a focused web search and collecting useful listing details in one place. Search results are sourced from the web and should be checked against their original listing pages.

## Live Demo

**[Open the Live Application](https://ai-search-job-agent.onrender.com)**

- [GitHub Repository](https://github.com/neelkRemalli/Ai_Search-Job_Agent)
- [API Documentation (OpenAPI / Swagger UI)](https://ai-search-job-agent.onrender.com/docs)

## Project Overview

Users enter a natural-language request in the browser, such as a desired role, location, or skill set. The FastAPI application validates the request and sends it through the service layer to a LangChain agent. The agent uses a Groq language model and can invoke the `search_jobs` tool, which queries Tavily's web search API.

The search tool normalizes Tavily results into Pydantic-validated job records, retaining details supplied by the search results such as title, company, location, description, skills, posting date, remote status, and source URL. Duplicate or invalid listings are filtered, and the requested result count is capped. The browser receives structured listing cards; the authenticated `/jobs/search` API returns the agent's text answer. The application does not independently verify that a listing is still active.

## Features

- Natural-language job searches through a browser interface and API.
- LangChain agent constructed with `create_agent`.
- Groq LLM integration through `langchain-groq`.
- Tavily web search integration with configured timeouts and bounded retries.
- Pydantic request, settings, and job posting validation.
- FastAPI backend with OpenAPI documentation.
- Web-based user interface served by the FastAPI application.
- Bearer token authentication for the `/jobs/search` API endpoint.
- Safe error handling for provider and application failures.
- In-memory rate limiting for API and public UI searches.
- Duplicate-result detection using normalized URLs and job title/company identity.
- Result limits, including parsing explicit requested counts and limiting search results.
- Automated tests for configuration, schemas, API, service, agent, and search tool behavior.

## Architecture

```mermaid
flowchart TD
    U[User] --> F[FastAPI: UI or API route]
    F --> S[Service Layer]
    S --> A[LangChain Agent: create_agent]
    A --> G[Groq LLM]
    A --> T[Tavily Search Tool]
    T --> R[Result Processing and Pydantic Validation]
    R --> A
    A --> S
    S --> O[Response to User]
```

- **FastAPI (`app/api.py`)** serves the interface, health check, UI search route, authenticated API route, request validation, authentication, and rate limits.
- **Service layer (`app/service.py`)** invokes the agent, extracts search tool output, applies requested result limits, and wraps invocation errors.
- **LangChain agent (`app/agent.py`)** connects the configured Groq chat model to the `search_jobs` tool and directs the model to ground job searches in tool results.
- **Search tool (`app/tools.py`)** sends a request to Tavily, handles provider failures, normalizes results, removes duplicates, and validates job records.
- **Result processing** uses Pydantic schemas and route-level filtering to return structured listings to the UI; the API route returns the agent's answer text.

## Technology Stack

| Technology | Purpose |
| --- | --- |
| Python 3.12 | Application runtime |
| LangChain | Agent construction and tool integration |
| Groq (`langchain-groq`) | Hosted chat model used by the agent |
| Tavily | Web search provider for job listing research |
| Pydantic | Settings, request, and job result validation |
| FastAPI | Web application, API routes, and OpenAPI docs |
| HTML, CSS, JavaScript | Browser interface, embedded in `app/templates/index.html` |
| Pytest, HTTPX | Automated tests and in-process API client |
| uv | Dependency management and lockfile-based installation |
| Docker | Container image and runtime configuration |
| Render | Public hosting configured with a Render Blueprint |

## Project Structure

```text
Ai_Search-Job_Agent/
├── app/
│   ├── __init__.py
│   ├── agent.py
│   ├── api.py
│   ├── config.py
│   ├── main.py
│   ├── schemas.py
│   ├── service.py
│   ├── tools.py
│   └── templates/
│       └── index.html
├── tests/
│   ├── __init__.py
│   ├── test_agent.py
│   ├── test_api.py
│   ├── test_config.py
│   ├── test_main.py
│   ├── test_schemas.py
│   ├── test_service.py
│   └── test_tools.py
├── .env.example
├── Dockerfile
├── pyproject.toml
├── README.md
├── render.yaml
└── uv.lock
```

### Application files

| File | Responsibility |
| --- | --- |
| `app/__init__.py` | Marks `app` as a Python package. |
| `app/agent.py` | Configures the Groq chat model, system instructions, and LangChain agent with `create_agent`. |
| `app/api.py` | Defines the FastAPI application, UI and API routes, authentication, request middleware, rate limits, and UI result processing. |
| `app/config.py` | Loads environment settings, validates values, and stores credentials as secret strings. |
| `app/main.py` | Provides an optional interactive terminal entry point. |
| `app/schemas.py` | Defines validated search request, job posting, and response models. |
| `app/service.py` | Invokes the agent and extracts, deduplicates, and limits its tool results. |
| `app/tools.py` | Calls Tavily, applies retries and timeouts, and normalizes and validates search results. |
| `app/templates/index.html` | Contains the web interface markup, styles, and browser-side search and result rendering. |

### Test files

| File | Coverage |
| --- | --- |
| `tests/__init__.py` | Marks `tests` as a Python package. |
| `tests/test_agent.py` | Agent construction and provider configuration. |
| `tests/test_api.py` | HTTP routes, UI behavior, authentication, rate limiting, validation, and error responses. |
| `tests/test_config.py` | Environment settings, defaults, required credentials, and invalid values. |
| `tests/test_main.py` | Terminal interface input, output, and exit behavior. |
| `tests/test_schemas.py` | Request and job response model validation. |
| `tests/test_service.py` | Agent invocation, result extraction, requested counts, deduplication, and failures. |
| `tests/test_tools.py` | Tavily result normalization, validation, deduplication, retries, and provider failures. |

### Important root files

- **`.env.example`** lists the supported environment variables with empty credential placeholders and configuration defaults.
- **`pyproject.toml`** declares the package metadata, Python requirement, runtime and development dependencies, and pytest settings.
- **`uv.lock`** pins the resolved dependency versions used by `uv sync --locked` and the container build.
- **`Dockerfile`** builds the Python 3.12 container, installs locked runtime dependencies, configures health checks, and starts Uvicorn.
- **`render.yaml`** describes the Render Docker web service, health check, deployment trigger, and environment variables.
- **`README.md`** documents the project and local usage.

## Prerequisites

- Python 3.12 or later within the configured Python 3.12 project requirement (`requires-python = ">=3.12"`).
- [uv](https://docs.astral.sh/uv/) for installing from the committed lockfile.
- A Groq API key and a Tavily API key.
- Docker is optional for running the container locally.

## Installation and Local Setup

Clone and enter the project:

```bash
git clone https://github.com/neelkRemalli/Ai_Search-Job_Agent.git
cd Ai_Search-Job_Agent
```

Create and activate a Python virtual environment if you want to manage the environment directly. On macOS/Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```

Install the project and development dependencies from the locked configuration using uv:

```bash
uv sync --locked --all-extras
```

The `dev` extra includes Pytest and HTTPX. `uv sync` manages the project environment, so manually creating a virtual environment is optional when using uv.

## Environment Variables

Create a `.env` file in the project root (copy `.env.example` if preferred) and set credentials using your own values:

```dotenv
GROQ_API_KEY=your_groq_api_key
TAVILY_API_KEY=your_tavily_api_key
APP_API_KEY=your_application_api_key
GROQ_MODEL=openai/gpt-oss-20b
GROQ_TIMEOUT_SECONDS=30
GROQ_MAX_RETRIES=2
TAVILY_TIMEOUT_SECONDS=10
TAVILY_MAX_RETRIES=2
API_RATE_LIMIT_PER_MINUTE=30
```

| Variable | Required | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | Yes | Authenticates requests to the Groq model provider. |
| `TAVILY_API_KEY` | Yes | Authenticates web searches through Tavily. |
| `APP_API_KEY` | For `/jobs/search` | Expected Bearer token for the authenticated API route. |
| `GROQ_MODEL` | No | Groq model identifier; defaults to `openai/gpt-oss-20b`. |
| `GROQ_TIMEOUT_SECONDS` | No | Groq request timeout; defaults to `30`. |
| `GROQ_MAX_RETRIES` | No | Maximum configured Groq retries; defaults to `2`. |
| `TAVILY_TIMEOUT_SECONDS` | No | Timeout for a Tavily HTTP attempt; defaults to `10`. |
| `TAVILY_MAX_RETRIES` | No | Maximum Tavily retries; defaults to `2`. |
| `API_RATE_LIMIT_PER_MINUTE` | No | Authenticated API request limit per minute; defaults to `30`. |

Do not commit `.env` or put real credentials in documentation or `.env.example`.

## Run the Application

From the project root, start the web application with:

```bash
uv run uvicorn app.api:app --host 127.0.0.1 --port 8000
```

- Web interface: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- API documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Health check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

Open the web interface, describe the roles you want to research, and select **Search jobs**. Results appear as listing cards with source links when available. The optional terminal interface can be started with `uv run python -m app.main`.

## API Usage

| Method | Endpoint | Purpose | Authentication |
| --- | --- | --- | --- |
| `GET` | `/health` | Liveness check; does not call external providers. | None |
| `GET` | `/` | Serves the browser search interface. | None |
| `POST` | `/ui/search` | Searches for listings and returns structured results for the browser. Query length is limited to 500 characters. | None; limited to 5 requests per minute per client address. |
| `POST` | `/jobs/search` | Runs an agent search and returns its text answer as JSON. | Required: `Authorization: Bearer <APP_API_KEY>` |

Example authenticated API request (replace the placeholder with the value configured in your local environment):

```bash
curl http://127.0.0.1:8000/jobs/search \
  -H "Authorization: Bearer your_application_api_key" \
  -H "Content-Type: application/json" \
  -d '{"query":"remote Python engineer jobs"}'
```

The request body uses a `query` string. A successful response has the form `{"answer":"..."}`. The API requires a configured `APP_API_KEY`; requests without a valid Bearer token receive an authentication error. The configured API rate limit defaults to 30 requests per minute per key. The `/docs` page provides interactive OpenAPI documentation.

## Running Tests

Run the complete test suite with:

```bash
uv run --locked pytest -q
```

Verified result for this repository: **94 passed**. Tests use mocks for external provider interactions rather than making live Groq or Tavily searches.

## Docker and Deployment

Build and run the Docker image locally (with `.env` present in the project root):

```bash
docker build -t ai-search-job-agent .
docker run --rm --env-file .env -p 8000:8000 ai-search-job-agent
```

The Dockerfile uses Python 3.12, installs runtime dependencies with `uv sync --locked --no-dev --no-install-project`, runs as a non-root user, and starts one Uvicorn worker. The container listens on the injected `PORT` value or defaults to `8000`, and its health check requests `/health`.

Render deployment is described in `render.yaml` as a Docker web service. It sets `/health` as the health check path, configures deployment after checks pass, generates `APP_API_KEY`, and expects `GROQ_API_KEY` and `TAVILY_API_KEY` to be entered as secret environment values. Configure those values in the Render service environment; do not commit them. The deployed application is available at [https://ai-search-job-agent.onrender.com](https://ai-search-job-agent.onrender.com).

## Limitations

- Results depend on external Tavily web search coverage and the information available on indexed pages.
- Job listings may be outdated, expired, or no longer accepting applications.
- Posting dates, location, and remote or hybrid status may be missing or ambiguous in source data.
- Search results are not guaranteed to be complete or accurate. Confirm role details, availability, and application instructions on the original listing page.

## Future Improvements

Possible future work could include persistent search history, richer filters and sorting, source freshness checks, and additional job listing providers. These are ideas for future development and are not represented as implemented features.

## Author

Project reference: [AI Job Research Agent on GitHub](https://github.com/neelkRemalli/Ai_Search-Job_Agent).
