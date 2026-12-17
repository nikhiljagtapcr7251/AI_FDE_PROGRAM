"""
config — environment loading and validation.

Loads API keys from the project-root `.env` file and fails fast with a
helpful message if any key is missing, so users never hit a cryptic
mid-run stack trace from a framework internals layer.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Project root = the directory containing this `common/` package.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load `.env` from the project root regardless of the current working
# directory (so `python webui/server.py` works just as well as `python
# langgraph_agent.py`).
load_dotenv(PROJECT_ROOT / ".env")

# ---------------------------------------------------------------------------
# Model choice
# ---------------------------------------------------------------------------
# Every agent in every framework uses the same model so the comparison is
# fair. The default is gpt-5-mini — same GPT-5 family and behavior at a
# fraction of the cost, ideal for demo runs. Override per run if you want
# the full model:
#
#     DEMO_MODEL=gpt-5 python langgraph_agent.py NVDA
#
# Note: GPT-5 models are reasoning models — they reject a custom
# `temperature`, and we ask for LOW reasoning effort where the framework
# lets us, to keep runs fast and cheap.
MODEL = os.getenv("DEMO_MODEL", "gpt-5-mini")

# ---------------------------------------------------------------------------
# API keys
# ---------------------------------------------------------------------------
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "")


def validate_keys() -> None:
    """Exit with a clear message if any required API key is missing."""
    missing = [
        name
        for name, value in [
            ("OPENAI_API_KEY", OPENAI_API_KEY),
            ("TAVILY_API_KEY", TAVILY_API_KEY),
            ("FINNHUB_API_KEY", FINNHUB_API_KEY),
        ]
        if not value
    ]
    if missing:
        sys.exit(
            f"Missing API key(s): {', '.join(missing)}\n"
            f"Copy .env.example to .env and fill in your keys "
            f"(expected at {PROJECT_ROOT / '.env'})."
        )