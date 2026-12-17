"""
crewai_agent.py — AI Stock Research Team, built with CrewAI.
============================================================

THE FRAMEWORK IN ONE SENTENCE
    CrewAI models a multi-agent system like a HUMAN TEAM: each agent gets
    a role, a goal and a backstory; tasks are assigned to agents; a
    "crew" executes the tasks through a chosen process (sequential or
    hierarchical) — you describe the org chart, CrewAI runs the meeting.

WHAT THIS DEMO SHOWCASES (CrewAI's signature strengths)
    * Role/goal/backstory agent design — prompts read like job postings
    * Declarative Task objects with `expected_output` quality contracts
    * `context=[...]` wiring — a task automatically receives the output
      of earlier tasks
    * The least orchestration code of the four frameworks: no graph, no
      conversation loop — just describe the team and call `kickoff()`

THE PIPELINE (identical use case in all four framework files)

    📊 Market Data Agent ─► 📰 News Researcher ─► 🔍 Analyst ─► ✍️ Report Writer
              (Process.sequential — each task feeds the next)

WHEN TO PICK CREWAI
    Fast prototyping, content/research pipelines, teams who think in
    roles rather than graphs. Trade-off: less fine-grained control over
    the execution flow — the framework decides the internal loop.

RUN IT
    python crewai_agent.py NVDA
"""

import os

# Silence CrewAI's anonymized telemetry for clean, self-contained runs.
# (Must be set before importing crewai.)
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

from crewai import Agent, Crew, LLM, Process, Task
from crewai.tools import tool

from common import tools as data
from common.config import MODEL
from common.console import run_cli

# ---------------------------------------------------------------------------
# 1. TOOLS — wrap the shared data functions in CrewAI's @tool decorator
# ---------------------------------------------------------------------------
# CrewAI reads the decorated function's NAME, ARGS and DOCSTRING to teach
# the LLM when/how to call it, so the docstrings below are prompts, not
# comments. The implementations live in common/tools.py (same code every
# framework uses — only the wrapper differs).


@tool("Get stock quote")
def stock_quote_tool(ticker: str) -> str:
    """Get the real-time quote for a stock ticker: current price,
    day change, day range, open and previous close."""
    return data.get_stock_quote(ticker)


@tool("Get company profile")
def company_profile_tool(ticker: str) -> str:
    """Get the company profile: name, exchange, industry, market cap,
    IPO date and website."""
    return data.get_company_profile(ticker)


@tool("Get key financial metrics")
def financials_tool(ticker: str) -> str:
    """Get key financial metrics: P/E, P/S, margins, ROE, growth rates
    and 52-week price range."""
    return data.get_basic_financials(ticker)


@tool("Get analyst recommendations")
def recommendations_tool(ticker: str) -> str:
    """Get Wall Street analyst recommendation trends (buy/hold/sell
    counts for recent months)."""
    return data.get_analyst_recommendations(ticker)


@tool("Search recent news")
def news_search_tool(query: str) -> str:
    """Search the web for recent news. Use a focused query such as
    'NVDA NVIDIA stock news earnings'."""
    return data.search_stock_news(query, max_results=5)


# ---------------------------------------------------------------------------
# 2. THE CREW — agents defined like a hiring plan, tasks like a project brief
# ---------------------------------------------------------------------------

def build_crew(ticker: str, emit) -> Crew:
    # One LLM for the whole crew. CrewAI routes model strings through
    # LiteLLM, so "gpt-5" (or "anthropic/claude-...") just works.
    llm = LLM(model=MODEL)

    # --- Agents: WHO is on the team -------------------------------------
    # The backstory is not decoration — CrewAI injects role+goal+backstory
    # into the system prompt, and it measurably shapes tone and rigor.
    market_data_agent = Agent(
        role="Market Data Agent",
        goal=f"Collect complete, accurate market data for {ticker}",
        backstory=(
            "A meticulous market-data specialist. You always pull the quote, "
            "company profile, key financial metrics AND analyst "
            "recommendations before reporting back. You never invent numbers."
        ),
        tools=[stock_quote_tool, company_profile_tool,
               financials_tool, recommendations_tool],
        llm=llm,
        verbose=False,
    )

    news_researcher = Agent(
        role="News Researcher",
        goal=f"Find and summarize the most relevant recent news about {ticker}",
        backstory=(
            "A veteran financial journalist with a nose for the stories that "
            "actually move stocks. You separate signal from noise and always "
            "note overall sentiment."
        ),
        tools=[news_search_tool],
        llm=llm,
        verbose=False,
    )

    analyst = Agent(
        role="Analyst",
        goal="Turn raw research into sharp, numbers-driven investment insights",
        backstory=(
            "A buy-side equity analyst known for balanced bull/bear thinking. "
            "You cite concrete figures and refuse to hand-wave."
        ),
        llm=llm,
        verbose=False,  # no tools — pure reasoning over the context it receives
    )

    report_writer = Agent(
        role="Report Writer",
        goal="Produce a polished, concise markdown investment brief",
        backstory=(
            "A financial editor who turns dense analysis into clear prose "
            "that a busy reader absorbs in two minutes."
        ),
        llm=llm,
        verbose=False,
    )

    # --- Live progress events for the CLI / web UI ----------------------
    # CrewAI runs kickoff() as one blocking call, so we hook per-task
    # callbacks to stream progress. Each callback receives a TaskOutput.
    roles = ["Market Data Agent", "News Researcher", "Analyst", "Report Writer"]

    def progress(task_output, idx=[0]):  # idx: mutable counter across calls
        emit({"type": "agent_done", "agent": roles[idx[0]],
              "output": task_output.raw})
        idx[0] += 1
        if idx[0] < len(roles):
            emit({"type": "agent_start", "agent": roles[idx[0]],
                  "task": f"task {idx[0] + 1} of {len(roles)}"})

    # --- Tasks: WHAT the team must deliver -------------------------------
    # `expected_output` acts as a per-task quality contract, and
    # `context=[...]` pipes a previous task's output into the prompt.
    market_data_task = Task(
        description=(
            f"Gather full market data for {ticker}: real-time quote, company "
            f"profile, key financial metrics, and analyst recommendations. "
            f"Use ALL of your tools."
        ),
        expected_output="A structured summary of all four data sets with exact figures.",
        agent=market_data_agent,
        callback=progress,
    )

    news_task = Task(
        description=(
            f"Search for recent news about {ticker} and summarize the 5 most "
            f"market-relevant stories. Conclude with one line on overall "
            f"sentiment (positive/neutral/negative)."
        ),
        expected_output="5-7 bullet points of news takeaways plus a sentiment line.",
        agent=news_researcher,
        callback=progress,
    )

    analysis_task = Task(
        description=(
            f"Using the market data and news research, produce for {ticker}: "
            f"three key insights, top-3 bull points, top-3 bear points, and a "
            f"one-line stance (bullish/neutral/bearish + conviction). "
            f"Cite concrete numbers."
        ),
        expected_output="A structured analysis with insights, bull/bear cases and a stance.",
        agent=analyst,
        context=[market_data_task, news_task],  # ← receives BOTH outputs
        callback=progress,
    )

    writing_task = Task(
        description=(
            f"Write a concise markdown investment brief (~400 words) on "
            f"{ticker} with sections: ## Snapshot, ## Recent News, "
            f"## Bull vs Bear, ## Bottom Line. End with a one-line "
            f"'not financial advice' disclaimer."
        ),
        expected_output="A polished markdown investment brief.",
        agent=report_writer,
        context=[analysis_task],
        callback=progress,
    )

    # --- The crew: HOW the team works ------------------------------------
    return Crew(
        agents=[market_data_agent, news_researcher, analyst, report_writer],
        tasks=[market_data_task, news_task, analysis_task, writing_task],
        process=Process.sequential,  # try Process.hierarchical for a manager-led crew
        verbose=False,
    )


def run_pipeline(ticker: str, emit) -> str:
    """Shared entry point used by both the CLI and the web UI."""
    crew = build_crew(ticker, emit)
    emit({"type": "agent_start", "agent": "Market Data Agent",
          "task": "task 1 of 4"})
    result = crew.kickoff()          # one call runs the whole team
    report = result.raw              # CrewOutput.raw = final task's output
    emit({"type": "final_report", "report": report})
    return report


if __name__ == "__main__":
    run_cli(
        framework="CrewAI",
        pattern="Role-based crew — sequential process with task context passing",
        run_pipeline=run_pipeline,
    )