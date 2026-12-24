# Day 3 FastAPI POC: step-by-step usage guide

This guide walks through the API in order: start it, register a user, get a
token, use the protected task endpoints, run the tests, and stop the service.
The sample is for learning locally; it is not a production-ready auth system.

## What you are running

The POC is a task API. Each task belongs to the user who created it. FastAPI
validates incoming JSON, SQLModel stores users and tasks in SQLite, and a JWT
proves who is making a protected request.

```mermaid
flowchart LR
    A[PowerShell: docker compose up] --> B[Docker builds the image]
    B --> C[Container starts Uvicorn]
    C --> D[FastAPI routes]
    E[Browser or API client] -->|localhost:8002| F[Docker port mapping]
    F -->|container port 8000| D
    D --> G[Auth dependency checks JWT]
    G --> H[SQLModel session]
    H --> I[(SQLite named volume)]
```

For a protected task request, the sequence is:

1. Register an account.
2. Log in to receive a signed access token.
3. Send that token in the `Authorization: Bearer ...` header.
4. FastAPI validates the token and loads the current user.
5. The task route reads or changes only that user's tasks in SQLite.
6. FastAPI returns a JSON response and an HTTP status code.

### What FastAPI is doing for you

- At startup, the app creates the SQLite tables if they do not exist.
- Dependency injection gives routes a database session and, for protected
  routes, the authenticated user. Routes only return or change that user's
  tasks.
- Request schemas validate JSON; response schemas shape returned JSON and keep
  password hashes out of public responses.
- Middleware adds an `X-Process-Time` response header.
- CORS allows `http://localhost:3000` by default. Change `CORS_ORIGINS` if a
  browser-based frontend runs at a different origin.
- `/health` is an `async def` route. SQLModel CRUD routes use a synchronous
  session, so they are regular `def` handlers. Creating a task also schedules
  an async log follow-up in the background.

## Step 1: choose how to run it

Use **Docker** or **run locally**; you do not need both. The current Compose
configuration uses host port `8002`, so it can run alongside the Day-24
services on ports `8000` and `8001`.

### Option A: run with Docker (recommended)

Open PowerShell and change to the project folder:

```powershell
Set-Location 'C:\AI Engineer Program - Servion\AI_FDE_PROGRAM\Day-3-FAST_API_AND_TESTING'
```

Create a local environment file and replace the example JWT secret with a
unique random value. To generate one:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Copy the printed value into `.env` as `JWT_SECRET=...`:

```powershell
Copy-Item .env.example .env
notepad .env
```

Build and start the API in the background:

```powershell
docker compose up --build -d
docker compose ps
```

The API is now available at:

- Interactive documentation: <http://localhost:8002/docs>
- Health check: <http://localhost:8002/health>

Compose stores the database in a named Docker volume, so users and tasks remain
when the container is restarted. `docker compose down` stops and removes the
container but keeps that data.

If port `8002` is already taken, choose a different host port in the same
PowerShell session before starting Compose:

```powershell
$env:HOST_PORT = '8003'
docker compose up --build -d
```

Then use `http://localhost:8003` instead of `http://localhost:8002`.

### Option B: run directly with Python

From the project folder, create and activate a virtual environment, install the
development dependencies, and create `.env` as described above:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
notepad .env
```

Start Uvicorn on port `8003` to avoid colliding with the Day-24 services:

```powershell
uvicorn app.main:app --reload --port 8003
```

Use <http://127.0.0.1:8003/docs> for interactive docs and
<http://127.0.0.1:8003/health> for the health response. Stop the local server
with `Ctrl+C`.

The local database is `fastapi_poc.db` in the current project folder. The
Docker run instead stores its database in the Compose volume.

## Step 2: check that the API is ready

Open `/health` in a browser, or send this in PowerShell:

```powershell
$baseUrl = 'http://localhost:8002'
Invoke-RestMethod -Uri "$baseUrl/health"
```

Expected response:

```json
{"status":"ok"}
```

For the local Python option, set `$baseUrl = 'http://127.0.0.1:8003'`.

You can also open `/docs`. It lists every route and lets you send requests
without writing a separate client.

## Step 3: register a user

In `/docs`, expand `POST /auth/register`, choose **Try it out**, and submit:

```json
{
  "username": "alice",
  "password": "learn-fastapi-123"
}
```

Or send it from PowerShell:

```powershell
$registerBody = @{
    username = 'alice'
    password = 'learn-fastapi-123'
} | ConvertTo-Json

$user = Invoke-RestMethod `
    -Uri "$baseUrl/auth/register" `
    -Method Post `
    -ContentType 'application/json' `
    -Body $registerBody

$user
```

The username must be 3–50 characters and use letters, numbers, `_`, `.`, or
`-`. The password must be 8–128 characters. The response includes the user ID
and username, but never the password or its stored hash. Registering the same
username again returns `409 Conflict`.

## Step 4: log in and get a JWT

Use `POST /auth/token` with the same username and password:

```powershell
$loginBody = @{
    username = 'alice'
    password = 'learn-fastapi-123'
} | ConvertTo-Json

$login = Invoke-RestMethod `
    -Uri "$baseUrl/auth/token" `
    -Method Post `
    -ContentType 'application/json' `
    -Body $loginBody

$token = $login.access_token
$login
```

The response contains `access_token`, `token_type` (`bearer`), and
`expires_in` (seconds; 1800 seconds, or 30 minutes, by default). Keep the token
private. Wrong credentials return `401 Unauthorized`.

### Authorize in the interactive docs

In `/docs`:

1. Click **Authorize**.
2. Paste the `access_token` value only (do not type the word `Bearer`).
3. Click **Authorize**, then close the dialog.

Swagger adds the `Bearer` scheme to protected requests. The token must be
authorized again after it expires.

### Make an authenticated request from PowerShell

PowerShell does not add the bearer prefix automatically, so include it in the
header:

```powershell
$headers = @{
    Authorization = "Bearer $token"
}
```

Use `$headers` for each protected task request below. Missing, invalid, or
expired tokens return `401 Unauthorized`.

## Step 5: create a task (Create)

`POST /tasks/` creates a task for the authenticated user. `title` is required;
`description` is optional.

```powershell
$taskBody = @{
    title = 'Learn FastAPI'
    description = 'Build and test a small REST API'
} | ConvertTo-Json

$task = Invoke-RestMethod `
    -Uri "$baseUrl/tasks/" `
    -Method Post `
    -ContentType 'application/json' `
    -Headers $headers `
    -Body $taskBody

$task
$taskId = $task.id
```

The API returns `201 Created` with the new task, including its `id`,
`completed` state, and `owner_id`. A background task logs a follow-up message
after the response; it does not delay the API response.

## Step 6: list and filter your tasks (Read collection)

`GET /tasks/` returns only the current user's tasks. `completed` and `limit` are
query parameters:

```powershell
# All of your tasks (default limit: 20)
Invoke-RestMethod -Uri "$baseUrl/tasks/" -Headers $headers

# Only incomplete tasks, returning at most five
Invoke-RestMethod -Uri "$baseUrl/tasks/?completed=false&limit=5" -Headers $headers
```

`completed` can be `true` or `false`. `limit` defaults to 20 and must be from 1
to 100.

## Step 7: read one task (Read item)

`GET /tasks/{task_id}` uses the task ID as a path parameter:

```powershell
Invoke-RestMethod -Uri "$baseUrl/tasks/$taskId" -Headers $headers
```

You get `404 Not Found` if the task does not exist **or belongs to another
user**. The API intentionally does not reveal whether someone else's task ID
exists.

## Step 8: update a task (Update)

`PATCH /tasks/{task_id}` changes only the fields you send. For example, mark it
complete:

```powershell
$updateBody = @{
    completed = $true
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "$baseUrl/tasks/$taskId" `
    -Method Patch `
    -ContentType 'application/json' `
    -Headers $headers `
    -Body $updateBody
```

You can update `title`, `description`, and/or `completed`. Send at least one
field; an empty object or invalid values return `422 Unprocessable Entity`.

## Step 9: delete a task (Delete)

`DELETE /tasks/{task_id}` removes the task:

```powershell
Invoke-WebRequest `
    -Uri "$baseUrl/tasks/$taskId" `
    -Method Delete `
    -Headers $headers `
    -UseBasicParsing
```

Expected status: `204 No Content`. There is no response body. A subsequent
`GET` for that ID returns `404`.

## All endpoints at a glance

| Method | Path | Auth required? | What it does |
| --- | --- | --- | --- |
| `GET` | `/health` | No | Return service status |
| `POST` | `/auth/register` | No | Create an account |
| `POST` | `/auth/token` | No | Check credentials and issue a JWT |
| `GET` | `/auth/me` | Yes | Return the authenticated user's public details |
| `POST` | `/tasks/` | Yes | Create a task |
| `GET` | `/tasks/` | Yes | List own tasks; optional `completed`, `limit` |
| `GET` | `/tasks/{task_id}` | Yes | Read one owned task |
| `PATCH` | `/tasks/{task_id}` | Yes | Partially update one owned task |
| `DELETE` | `/tasks/{task_id}` | Yes | Delete one owned task |

Common statuses: `200 OK`, `201 Created`, `204 No Content`, `401
Unauthorized`, `404 Not Found`, `409 Conflict` for duplicate username, and
`422 Unprocessable Entity` for invalid request data.

## Step 10: run the tests

From the project folder, with the virtual environment activated:

```powershell
pytest -v
```

Or call the environment's pytest executable directly:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

The tests use an in-memory SQLite database and FastAPI's `TestClient`; they do
not change the local `.db` file or make network calls.

## Step 11: inspect logs and stop Docker

To follow application logs (including the background task message):

```powershell
docker compose logs -f api
```

Press `Ctrl+C` to stop following logs. Stop the container with:

```powershell
docker compose down
```

This keeps the named database volume. Do not add `-v` unless you deliberately
want to delete the saved accounts and tasks.

## Troubleshooting

- **Port is already allocated:** use another port, for example
  `$env:HOST_PORT = '8003'`, then run `docker compose up --build -d` again.
- **Protected route returns 401:** log in again and send
  `Authorization: Bearer <access_token>`. Tokens expire.
- **A task returns 404:** check the task ID and make sure you are logged in as
  the user who owns it.
- **Request returns 422:** check the JSON field names, value types, lengths,
  and required fields in `/docs`.
- **Want a clean database:** `docker compose down -v` deletes the Docker volume
  and all saved POC data. This is intentionally a destructive reset.

## Where the implementation lives

- `app/main.py`: application startup, health route, middleware, and CORS.
- `app/routers/auth.py`: registration, login, and current-user route.
- `app/routers/tasks.py`: task CRUD endpoints and ownership checks.
- `app/schemas.py`: request validation and response models.
- `app/models.py` and `app/database.py`: SQLModel tables and SQLite sessions.
- `app/security.py` and `app/dependencies.py`: password hashing, JWTs, and
  authenticated-user dependency.
- `app/background.py`: post-response background task.
- `tests/`: API tests.
- `Dockerfile` and `compose.yaml`: container packaging and runtime settings.
