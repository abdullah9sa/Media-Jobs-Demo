# Media Jobs Service

Minimal FastAPI-based service that tracks media processing jobs and simulates an external provider callback. The project includes a simple HTML frontend, API key/provider token security, and Docker packaging.

## Tech Stack
- FastAPI + Pydantic v2
- SQLAlchemy 2 async + SQLite (aiosqlite)
- Uvicorn
- Plain HTML/JS frontend
- Docker (Python 3.11 slim)

## Configuration
Copy `.env.example` to `.env` and set:

| Variable | Description |
| --- | --- |
| `API_KEY` | Client API key required on `/jobs` endpoints |
| `PROVIDER_TOKEN` | Token required for `/jobs/webhook` |
| `DATABASE_URL` | Async SQLAlchemy URL (default SQLite) |
| `LOG_LEVEL` | Logging level (INFO, DEBUG, etc.) |

## Architecture (high level)

The service is intentionally small but structured with a production mindset:

- `backend/app/models.py`: SQLAlchemy models and table definitions (the persistence layer).
- `backend/app/schemas.py`: Pydantic models for request/response payloads (the API contract).
- `backend/app/services/jobs.py`: Job-related business logic and state transitions (domain/service layer).
- `backend/app/api/routes_*.py`: FastAPI routers that adapt HTTP requests onto the service layer.
- `backend/app/database.py` & `backend/app/deps.py`: Async engine/session management and security dependencies.
- `backend/app/main.py`: App factory, startup hook (creating tables), and serving the frontend index at `/`.

This separation loosely follows ideas from Netflix Dispatch: transport (FastAPI routes) is kept thin and delegates to a dedicated service module that owns job lifecycle logic and state transitions.

## Requirements mapping

How this project satisfies the challenge requirements:

- **Backend (FastAPI, Pydantic v2, SQLAlchemy 2 async)**:
  - `POST /jobs`: create a media job, store input params, and immediately transition it from `pending` to `running`.
  - `GET /jobs/{id}`: fetch a job by id, returning status and details.
  - `POST /jobs/webhook`: simulate a provider webhook that can complete or fail a job.
- **Security**:
  - Client endpoints (`/jobs`, `/jobs/{id}`) require an `x-api-key` header, validated against `API_KEY`.
  - The webhook (`/jobs/webhook`) requires an `x-provider-token` header, validated against `PROVIDER_TOKEN`.
  - Invalid or missing headers return `401 Unauthorized`.
- **Data persistence**:
  - Uses an async SQLAlchemy 2 engine with SQLite (`DATABASE_URL`) via `aiosqlite`.
  - Tables are created at startup by `create_tables()` in `backend/app/database.py`.
- **Health**:
  - `GET /healthz` runs a lightweight `SELECT 1` query to ensure the database connection is healthy.
- **DevOps**:
  - Dockerfile based on `python:3.11-slim` with pinned dependencies in `requirements.txt`.
  - Configuration via environment variables (`.env` file supported by `pydantic-settings`).
- **Frontend**:
  - Single `frontend/index.html` with plain JS that creates jobs, polls status, and shows result/error.

## Job lifecycle & state machine

Media jobs move through a simple but explicit state machine:

- `pending` → `running` → `completed`
- `pending` → `running` → `failed`

Key rules (enforced in `backend/app/services/jobs.py`):

- New jobs are created as `pending` and immediately transitioned to `running` once persisted.
- Only `pending` or `running` jobs may be completed or failed.
- Attempts to complete/fail a job from any other state raise an `InvalidJobStateError` and surface as `409 Conflict` from the webhook endpoint.

Both the simulated background worker and the webhook use the same service functions (`complete_job` and `fail_job`), ensuring that all transitions go through the same invariants and persistence logic.

## Local Development (no Docker)
1. Create and activate a virtualenv.
2. Install dependencies:
   ```bash
   pip install fastapi uvicorn[standard] sqlalchemy aiosqlite pydantic-settings
   ```
3. Run the API:
   ```bash
   uvicorn backend.app.main:app --reload
   ```
4. Open `frontend/index.html` with Live Server or any static server to interact with the UI (it expects the API at `http://localhost:8000`).

## Docker
```bash
docker build -t media-jobs .
docker run --env-file .env -p 8000:8000 media-jobs
```

## API Examples
Assuming `API_KEY=my-client` and `PROVIDER_TOKEN=my-provider`.

### Create Job
```bash
curl -X POST http://localhost:8000/jobs \
  -H "Content-Type: application/json" \
  -H "x-api-key: my-client" \
  -d '{"input_params": {"media_url": "https://example.com/a.mp4"}}'
```

### Get Job
```bash
curl -X GET http://localhost:8000/jobs/1 \
  -H "x-api-key: my-client"
```

### Webhook (provider)
```bash
curl -X POST http://localhost:8000/jobs/webhook \
  -H "Content-Type: application/json" \
  -H "x-provider-token: my-provider" \
  -d '{"job_id": 1, "status": "completed", "result": {"message": "done"}}'
```

## Frontend Usage
1. Start the backend (`uvicorn` or Docker).
2. Serve `frontend/index.html` (Live Server, `python -m http.server`, etc.).
3. Enter your API key and JSON input params; submit to create a job.
4. The page will poll for status and display the result or error.

## Notes
- **Security headers**: Client endpoints require `x-api-key`, webhook requires `x-provider-token`. Missing/invalid headers return `401`.
- **Simulated provider**: When a job is created, a background task randomly completes or fails it after a short delay. You can still call the webhook manually to override.

## Testing

Complete endpoint coverage lives under `tests/` and uses `pytest`, `pytest-asyncio`, and `httpx.AsyncClient` against the real FastAPI app. The suite boots the ASGI app in-process, points it at an isolated SQLite database, and stubs the background job simulator to keep assertions deterministic.

### Run the tests

```bash
pip install -r requirements.txt
pytest
```

By default the tests rely on the `.env` fallbacks defined in `tests/conftest.py`, so no extra configuration is necessary. The suite verifies:

- Root/frontend pages (`/` and `/webhook-tester`)
- `GET /healthz`
- Authenticated job creation and retrieval (`POST /jobs`, `GET /jobs/{id}`)
- Webhook behavior, including success, auth failures, and conflict scenarios (`POST /jobs/webhook`)


## If this were production

With more time, the next steps would be:

- Add proper database migrations (e.g. Alembic) instead of relying on `create_all()`.
- Make webhook handling idempotent (provider can safely retry the same payload).
- Add structured logging and tracing for job lifecycle events.
- Move background simulation to a real async worker/queue (Celery, RQ, or a simple task queue) instead of in-process tasks.
- Extend the UI with job history and basic filtering.

