# Day 19: Tracing, Observability, Monitoring, and Debugging AI Agents

This standalone proof of concept sends a prompt to a local Ollama model and
records the run as a Langfuse trace. Ollama performs inference locally; the
prompt and response are sent to the Langfuse endpoint configured in `.env`.

## Prerequisites

- Python 3.12 and the repository's `.venv312`
- Ollama running locally, with the selected model available
- A Langfuse project and its public/secret keys

## Setup on Windows

From the repository root, open PowerShell:

```powershell
Set-Location 'Day-19–Tracing_Observability-Monitoring_and_Debugging_AI_Agents'
Copy-Item .env.example .env
..\.venv312\Scripts\Activate.ps1
python -m pip install -r .\requirements.txt
```

Edit this folder's `.env` and set `LANGFUSE_PUBLIC_KEY` and
`LANGFUSE_SECRET_KEY` from your Langfuse project. Set `LANGFUSE_BASE_URL` to
the endpoint for your Langfuse region or self-hosted instance. Keep `.env`
private; it is ignored by Git.

The default model is `gemma4:latest`. Check installed Ollama models with
`ollama list`; if needed, start Ollama with `ollama serve` in another terminal
and install the model with `ollama pull gemma4:latest`. To use another
installed model, change `OLLAMA_MODEL` in `.env`.

## Run the POC

From the Day 19 folder:

```powershell
python .\langfuse_poc.py "Explain AI agent tracing in two sentences."
```

The script prints the model response. Open the Langfuse project dashboard to
inspect the trace, its root span, nested generation, prompt, output, and
timings. Use a non-sensitive sample prompt: prompt and response content are
transmitted to Langfuse for observability.
