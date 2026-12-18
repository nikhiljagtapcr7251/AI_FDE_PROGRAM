import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
import ollama


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

MODEL = os.getenv("OLLAMA_MODEL", "gemma4:latest")


@lru_cache(maxsize=1)
def get_client() -> ollama.Client:
    return ollama.Client(timeout=600.0)


def chat(
    messages: list[Any],
    *,
    tools: list[dict[str, Any]] | None = None,
    json_mode: bool = False,
    num_predict: int = 512,
) -> ollama.ChatResponse:
    request: dict[str, Any] = {
        "model": MODEL,
        "messages": messages,
        "think": False,
        "options": {"num_predict": num_predict},
    }
    if tools is not None:
        request["tools"] = tools
    if json_mode:
        request["format"] = "json"
    return get_client().chat(**request)
