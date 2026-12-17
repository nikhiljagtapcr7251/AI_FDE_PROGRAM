"""
common — shared building blocks used by all four framework demos.

Modules:
    config   — loads .env, validates API keys, exposes the model name
    tools    — plain-Python data tools (Finnhub market data, Tavily news search)
    console  — color-coded terminal output (rich) + the shared event protocol

The four framework files (langgraph_agent.py, crewai_agent.py,
autogen_agent.py, openai_agent.py) each wrap these SAME tools in their
framework's native tool format, so the only thing that differs between
the demos is the orchestration style — a fair, apples-to-apples comparison.
"""