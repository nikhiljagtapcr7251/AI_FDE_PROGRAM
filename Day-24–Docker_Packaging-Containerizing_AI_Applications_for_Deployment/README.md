# Day 24: Containerizing an AI API

A minimal FastAPI service packaged with Docker, inspired by the
[dockerize-fastapi-app example](https://github.com/BuildWithLal/dockerization/tree/master/03.%20dockerize-fastapi-app).

[Read the Day 24 flow guide](FLOW.md) for a diagram and explanation of how
Compose, Docker, Uvicorn, and the API work together.

The `/predict` endpoint runs a deterministic keyword-based text classifier. It
does not download a model, call an external AI provider, or need API keys. The
classifier is only a stand-in for an inference function; this POC demonstrates
how to package and run an API, not model quality.

## Run with Docker

Install and start Docker Desktop, then from this folder run:

```powershell
docker compose up --build
```

Open [http://localhost:8000/docs](http://localhost:8000/docs) for the
interactive API documentation. The health endpoint is at
[http://localhost:8000/health](http://localhost:8000/health).

Try a prediction in PowerShell:

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/predict `
  -Method Post `
  -ContentType 'application/json' `
  -Body '{"text":"This is a great and useful demo"}'
```

To stop the container, press `Ctrl+C`. To remove the Compose container:

```powershell
docker compose down
```

Alternatively, build and run the image directly:

```powershell
docker build -t day24-ai-api .
docker run --rm -p 8000:8000 day24-ai-api
```

The image runs as a non-root user and includes a Docker health check. Compose
also marks the container filesystem read-only, enables a temporary `/tmp`, and
disables privilege escalation.

## Run the production configuration

The production image runs Uvicorn with two worker processes. Its Compose
configuration retains the non-root, read-only, and no-privilege-escalation
settings, and restarts the container unless it is explicitly stopped. By
default it listens on port `8001` on the host so it can run alongside the
standard Compose service:

```powershell
docker compose -f compose.prod.yaml up --build -d
```

Open [http://localhost:8001/docs](http://localhost:8001/docs) or check
[http://localhost:8001/health](http://localhost:8001/health). To use host port
`8000` instead, stop the standard service or set `PROD_PORT=8000`.

Stop the production service with:

```powershell
docker compose -f compose.prod.yaml down
```

## Run locally without Docker

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

## Test

```powershell
python -m unittest discover -s tests -v
```
