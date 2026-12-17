"""
openai_agent.py — AI Stock Research Team, built with the OpenAI Agents SDK.
===========================================================================

THE FRAMEWORK IN ONE SENTENCE
    The OpenAI Agents SDK is the MINIMAL production loop: an Agent is
    instructions + tools + handoffs, a Runner executes it, and complex
    systems are composed from two primitives — "call another agent as a
    tool" and "hand the conversation off to another agent".

WHAT THIS DEMO SHOWCASES (the SDK's signature strengths)
    * AGENTS-AS-TOOLS: the Analyst *calls* the Market Data Agent and the
      News Researcher exactly like functions (they stay in the background)
    * HANDOFF: the Analyst then *transfers control* to the Report Writer,
      who owns the conversation from that point on
    * `@function_tool`: plain Python functions become tools — the SDK
      derives the JSON schema from type hints + docstrings automatically
    * Streamed run events for live progress (tool calls, handoffs, output)

THE PIPELINE (identical use case in all four framework files)

                       tool call            tool call
        🔍 Analyst ───► 📊 Market Data      📰 News Researcher
        (orchestrator)   (sub-agent)         (sub-agent)
             │
             │  handoff (control transfer)
             ▼
        ✍️ Report Writer ───► final brief

WHEN TO PICK THE OPENAI AGENTS SDK
    You want the smallest possible abstraction with production niceties
    (tracing, guardrails, sessions) and you live in the OpenAI ecosystem.
    Trade-off: fewer batteries included than CrewAI, less orchestration
    control than LangGraph, tightest coupling to one vendor.

RUN IT
    python openai_agent.py NVDA
"""

import asyncio

from agents import Agent, ItemHelpers, ModelSettings, Runner, function_tool
from openai.types.shared import Reasoning

from common import tools as data
from common.config import MODEL
from common.console import run_cli

# GPT-5 is a reasoning model — the SDK exposes reasoning effort through
# ModelSettings. "low" keeps the demo fast and cheap while staying smart.
SETTINGS = ModelSettings(reasoning=Reasoning(effort="low"))


# ---------------------------------------------------------------------------
# 1. TOOLS — @function_tool turns plain Python into agent tools
# ---------------------------------------------------------------------------
# The SDK builds each tool's JSON schema from the signature and docstring,
# so (as everywhere in this repo) the docstring is a prompt. The bodies
# delegate to common/tools.py — the same code every framework uses.


@function_tool
def get_stock_quote(ticker: str) -> str:
    """Get the real-time quote for a stock ticker: price, day change,
    day range, open and previous close."""
    return data.get_stock_quote(ticker)


@function_tool
def get_company_profile(ticker: str) -> str:
    """Get the company profile: name, exchange, industry, market cap,
    IPO date and website."""
    return data.get_company_profile(ticker)


@function_tool
def get_basic_financials(ticker: str) -> str:
    """Get key financial metrics: P/E, P/S, margins, ROE, growth rates
    and 52-week price range."""
    return data.get_basic_financials(ticker)


@function_tool
def get_analyst_recommendations(ticker: str) -> str:
    """Get Wall Street analyst recommendation trends (buy/hold/sell
    counts for recent months)."""
    return data.get_analyst_recommendations(ticker)


@function_tool
def search_stock_news(query: str) -> str:
    """Search the web for recent news with a focused query such as
    'NVDA NVIDIA stock news earnings'."""
    return data.search_stock_news(query, max_results=5)


# ---------------------------------------------------------------------------
# 2. THE AGENTS — instructions + tools (+ handoffs). That's the whole API.
# ---------------------------------------------------------------------------

market_data_agent = Agent(
    name="Market Data Agent",
    instructions=(
        "You are a market data specialist. For the requested ticker, call ALL "
        "FOUR tools (quote, profile, financials, recommendations) and return "
        "one structured summary of the numbers. Report — don't analyze."
    ),
    tools=[get_stock_quote, get_company_profile,
           get_basic_financials, get_analyst_recommendations],
    model=MODEL,
    model_settings=SETTINGS,
)

news_researcher = Agent(
    name="News Researcher",
    instructions=(
        "You are a financial news researcher. Search for recent news about "
        "the requested ticker and return 5-7 bullet takeaways, ending with "
        "one line: 'Overall news sentiment: positive/neutral/negative'."
    ),
    tools=[search_stock_news],
    model=MODEL,
    model_settings=SETTINGS,
)

report_writer = Agent(
    name="Report Writer",
    instructions=(
        "You are a financial writer. Using the analysis handed to you, write "
        "a concise markdown investment brief (~400 words) with sections: "
        "## Snapshot, ## Recent News, ## Bull vs Bear, ## Bottom Line. "
        "End with a one-line 'not financial advice' disclaimer."
    ),
    model=MODEL,
    model_settings=SETTINGS,
)

# The orchestrator demonstrates BOTH composition primitives at once:
#   tools=[agent.as_tool(...)]  → sub-agents invoked like functions,
#                                 results come back to the Analyst
#   handoffs=[report_writer]    → control TRANSFERS to the writer,
#                                 whose output ends the run
analyst = Agent(
    name="Analyst",
    instructions=(
        "You are an equity analyst orchestrating a research team.\n"
        "1. Call fetch_market_data AND fetch_news for the requested ticker.\n"
        "2. Synthesize the results: three key insights, top-3 bull points, "
        "top-3 bear points, and a one-line stance with conviction — citing "
        "concrete numbers.\n"
        "3. Then HAND OFF to the Report Writer, passing your full analysis, "
        "so they can write the final brief."
    ),
    tools=[
        market_data_agent.as_tool(
            tool_name="fetch_market_data",
            tool_description="Fetch quote, profile, financials and analyst "
                             "recommendations for a ticker.",
        ),
        news_researcher.as_tool(
            tool_name="fetch_news",
            tool_description="Fetch and summarize recent news for a ticker.",
        ),
    ],
    handoffs=[report_writer],
    model=MODEL,
    model_settings=SETTINGS,
)


# ---------------------------------------------------------------------------
# 3. THE RUN — streamed so the CLI/web UI can show live progress
# ---------------------------------------------------------------------------

# Map the SDK's internal tool names to the display-role that owns them,
# purely so the UI can color-code events consistently across frameworks.
TOOL_OWNER = {
    "fetch_market_data": "Analyst",
    "fetch_news": "Analyst",
    "get_stock_quote": "Market Data Agent",
    "get_company_profile": "Market Data Agent",
    "get_basic_financials": "Market Data Agent",
    "get_analyst_recommendations": "Market Data Agent",
    "search_stock_news": "News Researcher",
}


async def _run_streamed(ticker: str, emit) -> str:
    emit({"type": "agent_start", "agent": "Analyst",
          "task": f"orchestrate research on {ticker} via agent-tools, then hand off"})

    result = Runner.run_streamed(
        analyst,
        input=f"Research the stock {ticker} and produce an investment brief.",
    )

    # The streamed run yields typed events as they happen — ideal for UIs.
    async for event in result.stream_events():
        if event.type == "run_item_stream_event":
            item = event.item
            if item.type == "tool_call_item":
                name = getattr(item.raw_item, "name", "tool")
                emit({"type": "tool_call",
                      "agent": TOOL_OWNER.get(name, item.agent.name),
                      "tool": name, "args": ticker})
            elif item.type == "handoff_output_item":
                emit({"type": "message", "agent": "Analyst",
                      "text": f"🤝 Handoff: control transferred to "
                              f"{item.target_agent.name}."})
                emit({"type": "agent_start", "agent": item.target_agent.name,
                      "task": "write the final investment brief"})
            elif item.type == "message_output_item":
                emit({"type": "agent_done", "agent": item.agent.name,
                      "output": ItemHelpers.text_message_output(item)})

    report = result.final_output
    emit({"type": "final_report", "report": report})
    return report


def run_pipeline(ticker: str, emit) -> str:
    """Shared entry point used by both the CLI and the web UI."""
    return asyncio.run(_run_streamed(ticker, emit))


if __name__ == "__main__":
    run_cli(
        framework="OpenAI Agents SDK",
        pattern="Agents-as-tools + handoff — minimal primitives, production loop",
        run_pipeline=run_pipeline,
    )