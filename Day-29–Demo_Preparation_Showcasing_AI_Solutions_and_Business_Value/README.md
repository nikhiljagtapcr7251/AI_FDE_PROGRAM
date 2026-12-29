# Day 29 — Demo Preparation: Showcasing AI Solutions & Business Value

This package prepares a complete, **8–10 minute live technical demonstration** of the **CXone Implementation Assistant** running on **real local infrastructure**:

| Layer | Live Service Used | Evidence |
| --- | --- | --- |
| **Local LLM** | Ollama `gemma4:latest` (`think=False`) | Real executive summaries (`llm_mode=ollama:enhanced`) |
| **Local Dense Vector RAG** | Ollama `embeddinggemma:latest` (`768-dim` vectors) | Cached in `data/vector_cache/ollama_vectors.json` (`10` trusted docs, `1` untrusted excluded) |
| **Local Persistent DB** | SQLite (`data/demo_live.db`) | `6` sessions, `14` messages, `7` proposals, `8` audit logs (`155,648` bytes) |
| **Tool Protocol** | Standalone stdio MCP server (`cxone_mcp_server.py`) | 4 live read-only CXone tools with RBAC allowlist & fallback |
| **Orchestration** | Stateful LangGraph `StateGraph` + `MemorySaver` | Real per-node millisecond timings captured in rehearsal report |
| **API & UI** | FastAPI + built-in Web UI (`http://127.0.0.1:8027/`) | Pre-populated with real sessions from rehearsal |

## Quick Start (Live Demo in 2 Commands)

From the repository root (PowerShell):

```powershell
Set-Location 'Day-29–Demo_Preparation_Showcasing_AI_Solutions_and_Business_Value'

# 1. Pre-warm Ollama models, embed docs, populate demo_live.db, and measure real latency
..\.venv312\Scripts\python.exe scripts\run_live_rehearsal.py

# 2. Launch the live FastAPI server + Web UI wired to real Ollama & SQLite DB
.\scripts\start_live_demo.ps1
```

Open:
1. **Interactive Slide Deck:** [presentation/DEMO_DECK.html](presentation/DEMO_DECK.html) *(Arrow keys to navigate, `F` fullscreen, built-in 10-min timer)*
2. **Live Web UI:** `http://127.0.0.1:8027/` *(verify header shows `RAG: ollama` and `MCP: available (4 tools)`)*
3. **Swagger API Docs:** `http://127.0.0.1:8027/docs`

## Deliverables Map

| Deliverable | File |
| --- | --- |
| Interactive 12-Slide Presentation Deck | [presentation/DEMO_DECK.html](presentation/DEMO_DECK.html) |
| Deck Outline (Markdown) | [docs/DEMO_DECK_OUTLINE.md](docs/DEMO_DECK_OUTLINE.md) |
| 8–10 Minute Demo Script | [docs/DEMO_SCRIPT_8_TO_10_MIN.md](docs/DEMO_SCRIPT_8_TO_10_MIN.md) |
| Business Value & Real Measured Metrics | [docs/BUSINESS_VALUE_AND_METRICS.md](docs/BUSINESS_VALUE_AND_METRICS.md) |
| Individual Technical Contributions | [docs/INDIVIDUAL_CONTRIBUTIONS.md](docs/INDIVIDUAL_CONTRIBUTIONS.md) |
| Readiness Checklist, Plan B & Q&A | [docs/DEMO_CHECKLIST.md](docs/DEMO_CHECKLIST.md) |
| Live Demo Launcher Script | [scripts/start_live_demo.ps1](scripts/start_live_demo.ps1) |
| Live Rehearsal & Benchmark Script | [scripts/run_live_rehearsal.py](scripts/run_live_rehearsal.py) |
| Verified Live Rehearsal Report (JSON) | [reports/live_rehearsal_report.json](reports/live_rehearsal_report.json) |
| Live Env Config Template | [.env.live.example](.env.live.example) |
| CI-Safe Asset & Fallback Tests | [tests/test_day29_assets.py](tests/test_day29_assets.py) |
| GitHub Actions CI Workflow | [.github/workflows/day29-ci.yml](../.github/workflows/day29-ci.yml) |

## Recommended 8–10 Minute Timing

- **1 min:** Business problem & solution overview (Slides 1–3)
- **2 min:** Architecture, LangGraph workflow & security/MCP boundaries (Slides 4–6)
- **3 min:** Live application demo against real Ollama + SQLite + MCP (Slide 7 → Web UI)
- **1 min:** Testing, Day-28 defects resolved & CI (Slide 8)
- **1 min:** Individual technical contributions (Slide 9)
- **1–2 min:** Business value, measured latency, honest limitations & Q&A (Slides 10–12)
