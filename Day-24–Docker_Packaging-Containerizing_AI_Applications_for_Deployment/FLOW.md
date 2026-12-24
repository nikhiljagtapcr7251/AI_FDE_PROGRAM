# Day 24: How the Dockerized API runs

This project has two ways to start the same FastAPI application:

- **Standard:** `compose.yaml` builds with `Dockerfile` and publishes host port
  `8000`.
- **Production-style:** `compose.prod.yaml` builds with `Dockerfile.prod` and
  publishes host port `8001` by default.

Both configurations run the same code in `app/main.py`. The production-style
image starts two Uvicorn workers and its container restarts automatically if it
stops unexpectedly.

## 1. Start-up and image build

Run the command from this project folder. Compose reads the selected YAML file,
asks Docker to build an image from its Dockerfile, then creates and starts a
container from that image.

```mermaid
flowchart LR
    U[You run a Compose command] --> C{Compose file}
    C -->|docker compose up| D[compose.yaml]
    C -->|docker compose -f compose.prod.yaml up| P[compose.prod.yaml]
    D --> DF[Dockerfile]
    P --> PF[Dockerfile.prod]
    DF --> I[Docker image]
    PF --> I
    I --> K[Running container]
    K --> API[Uvicorn serves app.main:app]
```

The Dockerfiles use `requirements.txt` to install Python packages, copy the
`app` folder into the image, and run as a non-root `app` user. The production
Dockerfile uses the same steps, but starts Uvicorn with two worker processes.

## 2. A request through the running API

```mermaid
flowchart LR
    B[Browser or API client] -->|localhost:8000 standard<br/>localhost:8001 production| M[Docker port mapping]
    M -->|container port 8000| U[Uvicorn]
    U --> F[FastAPI route in app/main.py]
    F -->|POST /predict| V[Validate text request]
    V --> A[analyze_text keyword classifier]
    A --> R[JSON prediction response]
    F -->|GET /health| H[Health response: ok]
```

For example, `POST /predict` with `{"text":"great and useful"}` is validated,
then `analyze_text` looks for known positive and negative words and returns a
label, score, and matched terms. This is a deterministic demo classifier; it
does not call an LLM or load a model.

The port mapping means that a request to your computer's port `8001` is
forwarded to port `8000` inside the production container. The standard
configuration maps host port `8000` to that same container port. This is why
both configurations can run at once.

## What each file does

| File | Purpose |
| --- | --- |
| `compose.yaml` | Standard container settings and port mapping |
| `Dockerfile` | Instructions to build the standard image |
| `compose.prod.yaml` | Production-style container settings and host port |
| `Dockerfile.prod` | Instructions to build the production-style image |
| `requirements.txt` | Python dependencies installed into each image |
| `app/main.py` | FastAPI routes and the demo classifier |
| `.dockerignore` | Files omitted from the Docker build context |

Both Compose configurations run the container with a read-only filesystem,
temporary `/tmp`, and privilege escalation disabled. The Dockerfile health
check calls `/health` from inside the container periodically; it lets Docker
report whether the service is healthy.

## Commands to use

Start the standard configuration in the foreground:

```powershell
docker compose up --build
```

Start production-style in the background:

```powershell
docker compose -f compose.prod.yaml up --build -d
```

See running containers and health:

```powershell
docker compose ps
docker compose -f compose.prod.yaml ps
```

Stop one configuration without stopping the other:

```powershell
docker compose down
docker compose -f compose.prod.yaml down
```

To try the API, use `/docs` in a browser or send a request to `/predict`. The
standard API is at `http://localhost:8000`; production-style is at
`http://localhost:8001` by default.
