import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from langfuse import get_client
from ollama import Client


PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

MODEL = os.getenv("OLLAMA_MODEL", "gemma4:latest")


def run_poc(prompt: str) -> str:
    missing = [
        name
        for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY")
        if not os.getenv(name)
    ]
    if missing:
        raise RuntimeError(
            "Configure "
            + " and ".join(missing)
            + " in this folder's .env file before running the POC."
        )

    langfuse = get_client()
    messages = [
        {"role": "system", "content": "Answer clearly and concisely."},
        {"role": "user", "content": prompt},
    ]

    try:
        if not langfuse.auth_check():
            raise RuntimeError(
                "Langfuse authentication check failed; verify the project keys "
                "and base URL in .env."
            )
        with langfuse.start_as_current_observation(
            as_type="span",
            name="local-ollama-poc",
            input={"prompt": prompt, "model": MODEL},
        ) as trace:
            with langfuse.start_as_current_observation(
                as_type="generation",
                name="ollama-generation",
                model=MODEL,
                input=messages,
            ) as generation:
                response = Client(timeout=600.0).chat(
                    model=MODEL,
                    messages=messages,
                    think=False,
                    options={"num_predict": 256},
                )
                answer = response.message.content
                generation.update(output=answer)
            trace.update(output={"answer": answer})
        return answer
    finally:
        langfuse.flush()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Trace a local Ollama response with Langfuse."
    )
    parser.add_argument(
        "prompt",
        nargs="*",
        help="Prompt to send to the local Ollama model.",
    )
    args = parser.parse_args()
    prompt = " ".join(args.prompt) or "Explain AI agent tracing in two sentences."
    print(run_poc(prompt))


if __name__ == "__main__":
    main()
