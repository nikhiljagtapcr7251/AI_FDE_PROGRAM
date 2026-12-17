"""
webui/server.py — FastAPI web UI for the multi-agent framework comparison.
==========================================================================

Serves a single-page dashboard where you pick a framework + ticker and
watch the agent pipeline execute LIVE.

How it works
------------
Every framework file exposes the same function:

    run_pipeline(ticker, emit)   # emit(event: dict) streams progress

The CLI renders those events as rich terminal panels; this server simply
forwards the SAME events to the browser over Server-Sent Events (SSE).
One pipeline, two front-ends — nothing is reimplemented.

    browser ──GET /api/run?framework=langgraph&ticker=NVDA──► FastAPI
       ▲                                                        │
       └───────────── SSE stream of pipeline events ◄──────────┘
                          (worker thread runs run_pipeline)

RUN IT
    python webui/server.py          # then open http://localhost:8000
"""

import json
import queue
import sys
import threading
import time
from pathlib import Path

# Allow `python webui/server.py` from anywhere: put the project root on
# sys.path so `common` and the four framework modules import cleanly.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import markdown as md
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from common.config import MODEL, validate_keys

# Import the four pipelines up-front (CrewAI's import is slow, so paying
# the cost at server startup keeps the first request snappy).
import autogen_agent
import crewai_agent
import langgraph_agent
import openai_agent

FRAMEWORKS = {
    "langgraph": {
        "label": "LangGraph",
        "pattern": "Stateful graph — parallel fan-out/fan-in with typed shared state",
        "run": langgraph_agent.run_pipeline,
    },
    "crewai": {
        "label": "CrewAI",
        "pattern": "Role-based crew — sequential process with task context passing",
        "run": crewai_agent.run_pipeline,
    },
    "autogen": {
        "label": "AutoGen (AG2)",
        "pattern": "Group chat — LLM-selected speakers with constrained transitions",
        "run": autogen_agent.run_pipeline,
    },
    "openai": {
        "label": "OpenAI Agents SDK",
        "pattern": "Agents-as-tools + handoff — minimal primitives, production loop",
        "run": openai_agent.run_pipeline,
    },
}

app = FastAPI(title="Multi-Agent Framework Comparison")

STATIC_DIR = Path(__file__).resolve().parent / "static"

# Sentinel the worker thread pushes to signal "stream finished".
_DONE = object()


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/frameworks")
def frameworks():
    """Metadata the frontend uses to render the framework picker."""
    return {
        "model": MODEL,  # active model (default gpt-5-mini; DEMO_MODEL overrides)
        "frameworks": {key: {"label": v["label"], "pattern": v["pattern"]}
                       for key, v in FRAMEWORKS.items()},
    }


@app.get("/api/run")
def run(framework: str, ticker: str = "NVDA"):
    """Execute one framework's pipeline, streaming events as SSE."""
    fw = FRAMEWORKS.get(framework)
    if fw is None:
        raise HTTPException(404, f"Unknown framework '{framework}'")
    ticker = ticker.strip().upper()[:10] or "NVDA"

    events: queue.Queue = queue.Queue()

    def emit(event: dict) -> None:
        # The final report arrives as markdown; render it to HTML here so
        # the frontend needs zero client-side markdown code.
        if event.get("type") == "final_report":
            event = {**event,
                     "report_html": md.markdown(event["report"],
                                                extensions=["tables", "fenced_code"])}
        events.put(event)

    def worker() -> None:
        start = time.time()
        try:
            fw["run"](ticker, emit)
            events.put({"type": "done", "elapsed": round(time.time() - start, 1)})
        except Exception as exc:  # surface readable errors in the UI
            events.put({"type": "error", "message": f"{type(exc).__name__}: {exc}"})
            events.put({"type": "done", "elapsed": round(time.time() - start, 1)})
        finally:
            events.put(_DONE)

    threading.Thread(target=worker, daemon=True).start()

    def sse_stream():
        while True:
            try:
                event = events.get(timeout=600)  # generous cap per event gap
            except queue.Empty:
                yield 'data: {"type": "error", "message": "Timed out waiting for pipeline."}\n\n'
                break
            if event is _DONE:
                break
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(sse_stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})


if __name__ == "__main__":
    validate_keys()
    print("\n  🌐 Multi-Agent Framework Comparison — http://localhost:8000\n")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")