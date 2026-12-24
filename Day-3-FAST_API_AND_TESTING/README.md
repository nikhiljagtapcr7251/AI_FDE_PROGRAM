# Day 3: FastAPI and Testing POC

A small task REST API that demonstrates the FastAPI concepts for this lesson.
It uses SQLite with SQLModel, JWT bearer authentication, and pytest. It does
not need an external service or API key.

[Open the complete step-by-step usage guide](USAGE_GUIDE.md) for setup,
authentication, examples for every endpoint, testing, Docker, and
troubleshooting.

> **Learning project only:** the fallback JWT secret is for local development.
> Set a unique secret in `.env` before running, and do not use this sample as-is
> for a public production service.

## What this project covers

| Concept | Where to look |
| --- | --- |
| FastAPI app, docs, and health route | `app/main.py` |
| Path and query parameters | `app/routers/tasks.py` |
| Request validation and response models | `app/schemas.py` |
| HTTP status codes and CRUD | `app/routers/tasks.py`, `app/routers/auth.py` |
| Dependency injection | `app/database.py`, `app/dependencies.py` |
| Routers | `app/routers/` |
| SQLModel and SQLite | `app/models.py`, `app/database.py` |
| Password hashing, JWT login, protected routes | `app/security.py`, `app/routers/auth.py` |
| Async route and background task | `app/main.py`, `app/background.py` |
| Middleware and CORS | `app/main.py` |
| Pytest API tests | `tests/` |
| Docker image and Compose | `Dockerfile`, `compose.yaml` |

Database CRUD handlers use regular `def` functions with SQLModel's synchronous
session; FastAPI runs those handlers in its thread pool. `/health` is an
`async def` route. The task-create route also schedules an async background
follow-up after the response. For a database that is fully asynchronous, use
SQLAlchemy's async session and an async database driver.

## Run locally (PowerShell)

From this directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Edit `.env` and set `JWT_SECRET` to a long, random value. Then start the API:

```powershell
uvicorn app.main:app --reload --port 8003
```

Open [http://127.0.0.1:8003/docs](http://127.0.0.1:8003/docs) for the
interactive API documentation.

## API flow

1. `POST /auth/register` creates a user; only a password hash is stored.
2. `POST /auth/token` checks the credentials and returns a signed JWT.
3. In `/docs`, click **Authorize** and enter the access token; Swagger adds the
   `Bearer` scheme to the request.
4. Use the protected `/tasks/` routes to create, list, read, update, and delete
   tasks belonging to that user.

The task-list endpoint accepts `completed` and `limit` query parameters.
`GET /tasks/{task_id}` demonstrates a path parameter. The API returns standard
HTTP statuses such as `201` for creation, `204` for deletion, `401` for missing
or invalid credentials, `404` for an unavailable task, and `422` for invalid
input.

## Run the tests

```powershell
pytest
```

The tests use an isolated in-memory SQLite database and FastAPI's `TestClient`;
they do not call external services or alter the local development database.

## Run with Docker

Set `JWT_SECRET` in the shell or copy `.env.example` to `.env`, then run:

```powershell
docker compose up --build -d
```

The API is available at [http://localhost:8002/docs](http://localhost:8002/docs)
by default. Set `HOST_PORT` if you want to use another host port. Compose
persists the SQLite file in a named Docker volume. Stop the service with:

```powershell
docker compose down
```

## Suggested learning sequence

1. Try `/health`, then inspect generated OpenAPI docs at `/docs`.
2. Register and log in; examine the JWT response and bearer authorization.
3. Create a task, filter the list, update it, and delete it.
4. Read the pytest cases and change a request to see validation failures.
5. Inspect the router, database dependency, middleware, and Docker files.
