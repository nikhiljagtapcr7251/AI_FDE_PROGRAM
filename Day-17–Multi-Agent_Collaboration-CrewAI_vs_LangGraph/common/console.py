"""
console — color-coded terminal output + the shared event protocol.

The event protocol
------------------
Every framework demo exposes one function:

    run_pipeline(ticker: str, emit: Callable[[dict], None]) -> str

As the pipeline runs it calls `emit(event)` with small dict events. The
SAME pipeline therefore powers two front-ends:

    CLI    — `cli_emit` renders events as colored rich panels (this file)
    Web UI — webui/server.py forwards events to the browser over SSE

Event types:
    pipeline_start  {framework, ticker, pattern}
    agent_start     {agent, task}
    tool_call       {agent, tool, args}
    agent_done      {agent, output}
    message         {agent, text}      (conversation turn — used by AutoGen)
    final_report    {report}           (markdown string)
    error           {message}
"""

import argparse
import time

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.rule import Rule
from rich.text import Text

from common.config import MODEL, validate_keys

console = Console()

# One color per role, consistent across all four frameworks, so viewers can
# track "the same agent" while comparing frameworks.
AGENT_STYLES = {
    "Market Data Agent": ("cyan", "📊"),
    "News Researcher":   ("magenta", "📰"),
    "Analyst":           ("yellow", "🔍"),
    "Report Writer":     ("green", "✍️ "),
    "Orchestrator":      ("blue", "🎛️ "),
    "User Proxy":        ("white", "👤"),
}
DEFAULT_STYLE = ("bright_blue", "🤖")

# Intermediate outputs are truncated in the terminal to keep the run
# readable; the final report is always shown in full.
PREVIEW_CHARS = 900


def _style(agent: str) -> tuple[str, str]:
    return AGENT_STYLES.get(agent, DEFAULT_STYLE)


def _preview(text: str) -> str:
    text = (text or "").strip()
    if len(text) > PREVIEW_CHARS:
        return text[:PREVIEW_CHARS] + f"\n… [{len(text) - PREVIEW_CHARS} more chars truncated]"
    return text


def cli_emit(event: dict) -> None:
    """Render one pipeline event as colored terminal output."""
    etype = event.get("type")

    if etype == "pipeline_start":
        console.print()
        console.print(Panel(
            Text.assemble(
                ("Use case: ", "bold"), ("AI Stock Research Team\n", "bold white"),
                ("Framework: ", "bold"), (f"{event['framework']}\n", "bold bright_blue"),
                ("Pattern: ", "bold"), (f"{event['pattern']}\n", "italic"),
                ("Ticker: ", "bold"), (event["ticker"], "bold green"),
                ("   Model: ", "bold"), (MODEL, "bold magenta"),
            ),
            title="🤝 Multi-Agent System Demo",
            border_style="bright_blue",
        ))

    elif etype == "agent_start":
        color, emoji = _style(event["agent"])
        console.print(Rule(style=color))
        console.print(
            f"{emoji} [bold {color}]{event['agent']}[/] [dim]started[/] — {event.get('task', '')}"
        )

    elif etype == "tool_call":
        color, _ = _style(event.get("agent", ""))
        console.print(
            f"   [dim]🔧 tool:[/] [{color}]{event['tool']}[/][dim]({event.get('args', '')})[/]"
        )

    elif etype == "agent_done":
        color, emoji = _style(event["agent"])
        console.print(Panel(
            _preview(event.get("output", "")),
            title=f"{emoji} {event['agent']} — done",
            border_style=color,
            title_align="left",
        ))

    elif etype == "message":
        color, emoji = _style(event.get("agent", ""))
        console.print(Panel(
            _preview(event.get("text", "")),
            title=f"{emoji} {event.get('agent', 'Agent')} says",
            border_style=color,
            title_align="left",
        ))

    elif etype == "final_report":
        console.print()
        console.print(Rule("[bold green]📋 FINAL INVESTMENT BRIEF[/]", style="green"))
        console.print(Markdown(event.get("report", "")))
        console.print(Rule(style="green"))

    elif etype == "error":
        console.print(Panel(event.get("message", "unknown error"),
                            title="❌ Error", border_style="red"))


def run_cli(framework: str, pattern: str, run_pipeline) -> None:
    """Shared CLI entry point: parse the ticker argument, validate keys,
    run the pipeline with colored output, and time the run.

    Usage from a framework file:
        if __name__ == "__main__":
            run_cli("LangGraph", "Stateful graph …", run_pipeline)
    """
    parser = argparse.ArgumentParser(
        description=f"{framework} multi-agent stock research demo "
                    f"(same use case implemented in 4 frameworks)."
    )
    parser.add_argument("ticker", nargs="?", default="NVDA",
                        help="Stock ticker to research (default: NVDA)")
    args = parser.parse_args()
    ticker = args.ticker.upper()

    validate_keys()

    cli_emit({"type": "pipeline_start", "framework": framework,
              "ticker": ticker, "pattern": pattern})

    start = time.time()
    try:
        run_pipeline(ticker, cli_emit)
    except KeyboardInterrupt:
        console.print("\n[red]Interrupted by user.[/]")
        return
    except Exception as exc:  # surface a readable error instead of a stack dump
        cli_emit({"type": "error", "message": f"{type(exc).__name__}: {exc}"})
        raise SystemExit(1)

    console.print(f"\n[dim]✅ Completed in {time.time() - start:.1f}s "
                  f"using {framework} + {MODEL}[/]\n")