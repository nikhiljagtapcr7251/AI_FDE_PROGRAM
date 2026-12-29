# Day 30 / 30 — Final Capstone: Enterprise CXone AI Assistant

A **100% standalone, single-project** culmination of the entire **30-Day AI Forward Deployed Engineer (FDE) Program** — integrating **every concept from Day 1 through Day 29** into one runnable local application powered by **real local Ollama (`gemma4:latest` + `embeddinggemma:latest`), persistent SQLite DB, standalone stdio MCP server, LangGraph, RAG, Evaluation, Guardrails, Circuit Breaker, Metrics, Docker, CI, Web UI, and an interactive 12-slide presentation deck**.

## Quick Start (One Command!)

From this directory in PowerShell:

```powershell
.\scripts\start_demo.ps1
```

*(Pass `-OfflineMode` if running without Ollama.)*

Open:
- **Unified Web UI:** `http://127.0.0.1:8030/` *(tabs: Trace & MCP, History, KB + Upload, Metrics & Eval, 30-Day Map)*
- **Swagger OpenAPI Docs:** `http://127.0.0.1:8030/docs`
- **12-Slide Presentation Deck:** [presentation/DEMO_DECK.html](presentation/DEMO_DECK.html)

See [docs/STEP_BY_STEP_DEMO_GUIDE.md](docs/STEP_BY_STEP_DEMO_GUIDE.md) for the exact minute-by-minute walkthrough, and [docs/COMPLETE_CODEBASE_GUIDE.md](docs/COMPLETE_CODEBASE_GUIDE.md) for a complete **file-by-file breakdown, all 9 architecture/workflow diagrams, and every engineering strategy used**!

## Complete Day 1–30 Traceability Matrix

| Days | Concept | Where It Lives in Day 30 |
| --- | --- | --- |
| 1–2 | FDE Foundations & Typed Python | `app/config.py`, `pyproject.toml`, clean modular layout |
| 3 | FastAPI, CRUD, Auth & Testing | `app/main.py`, optional `X-API-Key` auth, `tests/` |
| 4–6 | LLMs, Structured Outputs & Context Engineering | Real Ollama `gemma4:latest` (`think=False`), Pydantic v2 `StructuredRequirement`, `PROMPT_VERSION` |
| 7–9 | Ingestion, Dense Vector Embeddings & RAG | `app/rag.py`: `.pdf/.txt/.md/.json` upload + real `embeddinggemma:latest` 768-dim vectors + TF-IDF/Chroma fallback |
| 10–11 | RAG Evaluation & Hardening | `app/evaluation.py`, `data/eval_dataset.json`, untrusted-doc filtering, upload hardening |
| 12–14 | Agents, LangGraph & Human Approval | `app/graph.py` (`StateGraph`, `MemorySaver`, conditional routing, `/decision` gate) |
| 15–16 | MCP Fundamentals & Python Server | `mcp_server/cxone_mcp_server.py` (4 read-only CXone tools over stdio) |
| 17–18 | Multi-Agent Orchestration | 8 bounded specialist nodes with timing traces |
| 19 | Tracing & Observability | `X-Trace-ID`, `GET /api/v1/metrics` (P50/P95/node latencies), SQLite `audit_logs` |
| 20 | Evaluation & Regression Testing | `POST /api/v1/eval/run` + `tests/test_day30_unified.py` |
| 21–22 | AI Security, Guardrails & RBAC | `app/errors.py` (direct/paraphrased/indirect injection + PII redaction on all fields), `TOOL_POLICY` |
| 23 | Reliability & Resilience | `app/reliability.py` (`CircuitBreaker` closed/open/half_open), retries, timeouts, graceful fallbacks |
| 24 | Docker Packaging | `Dockerfile`, `compose.yaml`, `.dockerignore` |
| 25 | GitHub Actions CI | [day30-ci.yml](../.github/workflows/day30-ci.yml) |
| 26 | Enterprise System Design | HLD/LLD/Sequence/State/MCP flows inside the app & Day 26/27 docs |
| 27 | Capstone Integration & UI/API Contract | `static/index.html`, `app/schemas.py`, OpenAPI `/docs` |
| 28 | E2E Validation & Defect Fixes | All 6 Day-28 defects (`DEF-01`..`DEF-06`) + **`OBS-02` word-boundary fix** baked in |
| 29–30 | Live Demo, Deck & Business Value | `presentation/DEMO_DECK.html`, `scripts/run_live_rehearsal.py`, `reports/day30_rehearsal_report.json` |

## Commands Cheat Sheet

```powershell
# Run standalone Day-30 test suite
..\.venv312\Scripts\python.exe -m unittest discover -s tests -v

# Run full live rehearsal against real Ollama + SQLite + MCP + Eval
..\.venv312\Scripts\python.exe scripts\run_live_rehearsal.py

# Start live app (http://127.0.0.1:8030/)
.\scripts\start_demo.ps1

# Or run via Docker Compose
docker compose up --build
```
