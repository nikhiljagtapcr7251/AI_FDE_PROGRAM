"""
langgraph_agent.py — AI Stock Research Team, built with LangGraph.
==================================================================

THE FRAMEWORK IN ONE SENTENCE
    LangGraph models a multi-agent system as an explicit STATE MACHINE:
    agents are nodes in a graph, a shared typed state flows along the
    edges, and YOU draw every edge — nothing is left to chance.

WHAT THIS DEMO SHOWCASES (LangGraph's signature strengths)
    * A typed shared state (`ResearchState`) that every agent reads/writes
    * PARALLEL fan-out: Market Data + News Research run simultaneously
    * Explicit fan-in: the Analyst waits for BOTH branches to finish
    * Nodes are plain Python functions — an "agent" can be an LLM call,
      a deterministic API call, or both. You are in full control.

THE PIPELINE (identical use case in all four framework files)

                    ┌── 📊 Market Data Agent (Finnhub) ──┐
        START ──────┤                                    ├──► 🔍 Analyst ──► ✍️ Report Writer ──► END
                    └── 📰 News Researcher (Tavily)  ────┘
                              (parallel branches)

WHEN TO PICK LANGGRAPH
    Complex/conditional flows, state persistence & checkpoints,
    human-in-the-loop pauses, production systems needing replay/debugging.
    Trade-off: the most concepts to learn of the four frameworks.

RUN IT
    python langgraph_agent.py NVDA
"""

import operator
from typing import Annotated, TypedDict

from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph

from common.config import MODEL
from common.console import run_cli
from common.tools import (
    get_analyst_recommendations,
    get_basic_financials,
    get_company_profile,
    get_stock_quote,
    search_stock_news,
)

# ---------------------------------------------------------------------------
# 1. THE SHARED STATE — LangGraph's core idea
# ---------------------------------------------------------------------------
# Every node receives this state and returns a *partial* update; LangGraph
# merges updates into the state as execution flows through the graph.
#
# `Annotated[..., operator.add]` on `raw_research` is a REDUCER: when the two
# parallel branches finish in the same step, their updates are concatenated
# instead of one overwriting the other. This is how LangGraph makes
# fan-in safe — a detail other frameworks hide from you (for better or worse).


class ResearchState(TypedDict):
    ticker: str
    raw_research: Annotated[list[str], operator.add]  # filled by BOTH parallel branches
    analysis: str                                     # filled by the Analyst
    report: str                                       # filled by the Report Writer


# One LLM client shared by all LLM-powered nodes. GPT-5 is a reasoning
# model; "low" effort keeps this demo fast and cheap while staying smart.
llm = ChatOpenAI(model=MODEL, reasoning_effort="low")


# ---------------------------------------------------------------------------
# 2. THE AGENTS — plain functions that read state and return updates
# ---------------------------------------------------------------------------
# Note the freedom LangGraph gives you: the Market Data Agent is purely
# deterministic (no LLM — just API calls), while the News Researcher mixes
# an API call WITH an LLM summarization. A node is whatever you need.


def make_market_data_agent(emit):
    """📊 Fetches quote, profile, financials & analyst recs from Finnhub."""

    def market_data_agent(state: ResearchState) -> dict:
        ticker = state["ticker"]
        emit({"type": "agent_start", "agent": "Market Data Agent",
              "task": f"fetch live market data for {ticker} (runs in parallel with News)"})

        sections = []
        for tool in (get_stock_quote, get_company_profile,
                     get_basic_financials, get_analyst_recommendations):
            emit({"type": "tool_call", "agent": "Market Data Agent",
                  "tool": tool.__name__, "args": ticker})
            sections.append(tool(ticker))

        market_data = "=== MARKET DATA (Finnhub) ===\n" + "\n\n".join(sections)
        emit({"type": "agent_done", "agent": "Market Data Agent", "output": market_data})
        return {"raw_research": [market_data]}  # partial state update

    return market_data_agent


def make_news_researcher(emit):
    """📰 Searches recent news via Tavily, then LLM-summarizes sentiment."""

    def news_researcher(state: ResearchState) -> dict:
        ticker = state["ticker"]
        emit({"type": "agent_start", "agent": "News Researcher",
              "task": f"search & summarize recent {ticker} news (runs in parallel with Market Data)"})

        emit({"type": "tool_call", "agent": "News Researcher",
              "tool": "search_stock_news", "args": f"{ticker} stock news"})
        raw_news = search_stock_news(f"{ticker} stock news earnings analysis", max_results=5)

        summary = llm.invoke(
            "You are a financial news researcher. Summarize the key takeaways "
            "from these headlines in 5-7 bullet points, and end with one line: "
            f"'Overall news sentiment: positive/neutral/negative'.\n\n{raw_news}"
        ).content

        news = f"=== NEWS RESEARCH (Tavily) ===\n{summary}"
        emit({"type": "agent_done", "agent": "News Researcher", "output": news})
        return {"raw_research": [news]}

    return news_researcher


def make_analyst(emit):
    """🔍 Synthesizes both research streams into bull/bear insights."""

    def analyst(state: ResearchState) -> dict:
        emit({"type": "agent_start", "agent": "Analyst",
              "task": "synthesize market data + news into insights (waits for both branches)"})

        analysis = llm.invoke(
            "You are a sharp equity analyst. Based ONLY on the research below, "
            "produce:\n1. Three key insights\n2. Top 3 bull case points\n"
            "3. Top 3 bear case points\n4. A one-line overall stance "
            "(bullish/neutral/bearish with conviction level).\nBe concrete — "
            "cite the numbers.\n\n" + "\n\n".join(state["raw_research"])
        ).content

        emit({"type": "agent_done", "agent": "Analyst", "output": analysis})
        return {"analysis": analysis}

    return analyst


def make_report_writer(emit):
    """✍️ Turns the analysis into a polished markdown investment brief."""

    def report_writer(state: ResearchState) -> dict:
        emit({"type": "agent_start", "agent": "Report Writer",
              "task": "write the final investment brief"})

        report = llm.invoke(
            f"You are a financial writer. Write a concise markdown investment "
            f"brief (~400 words) on {state['ticker']} with sections: "
            f"## Snapshot, ## Recent News, ## Bull vs Bear, ## Bottom Line. "
            f"Use the analyst's work below. End with a one-line disclaimer "
            f"that this is not financial advice.\n\n{state['analysis']}"
        ).content

        emit({"type": "agent_done", "agent": "Report Writer", "output": report})
        emit({"type": "final_report", "report": report})
        return {"report": report}

    return report_writer


# ---------------------------------------------------------------------------
# 3. THE GRAPH — where LangGraph earns its name
# ---------------------------------------------------------------------------

def build_graph(emit):
    """Wire agents into a graph: parallel fan-out → fan-in → sequential."""
    workflow = StateGraph(ResearchState)

    workflow.add_node("market_data", make_market_data_agent(emit))
    workflow.add_node("news", make_news_researcher(emit))
    workflow.add_node("analyst", make_analyst(emit))
    workflow.add_node("writer", make_report_writer(emit))

    # Fan-out: both research agents start immediately, IN PARALLEL.
    workflow.add_edge(START, "market_data")
    workflow.add_edge(START, "news")

    # Fan-in: passing a LIST of sources means "analyst runs only after
    # BOTH market_data and news have finished" — an explicit join.
    workflow.add_edge(["market_data", "news"], "analyst")

    workflow.add_edge("analyst", "writer")
    workflow.add_edge("writer", END)

    return workflow.compile()


def run_pipeline(ticker: str, emit) -> str:
    """Shared entry point used by both the CLI and the web UI."""
    app = build_graph(emit)
    final_state = app.invoke({"ticker": ticker, "raw_research": []})
    return final_state["report"]


if __name__ == "__main__":
    run_cli(
        framework="LangGraph",
        pattern="Stateful graph — parallel fan-out/fan-in with typed shared state",
        run_pipeline=run_pipeline,
    )