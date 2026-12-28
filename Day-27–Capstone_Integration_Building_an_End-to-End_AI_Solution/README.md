# Day 27 — Capstone Integration: End-to-End CXone Implementation Assistant

This capstone project integrates everything built across Days 1–26 of the **AI FDE Program** into a single, functional, end-to-end **CXone Implementation Assistant**:

- **FastAPI REST Backend** (`app/main.py`) with strict Pydantic v2 UI/API contracts, OpenAPI docs, trace IDs, and uniform error responses
- **Trust-Aware RAG Pipeline** (`app/rag.py`) with dynamic document CRUD, `.pdf`/`.txt`/`.md`/`.json` upload, hybrid TF-IDF cosine retrieval (plus optional ChromaDB + `sentence-transformers`), and untrusted-source filtering
- **Stateful LangGraph Agent Workflow** (`app/graph.py`) with `MemorySaver` checkpointer, conditional routing (`guardrail_check` → `requirement_analyst` → `clarification_node` OR `knowledge_retriever` → `mcp_tool_executor` → `solution_drafter` → `quality_validator` → `safe_fallback`), and Mermaid export
- **Live Stdio MCP Server & Resilient Client** (`mcp_server/cxone_mcp_server.py`, `app/mcp_client.py`) exposing 4 read-only CXone tools with role-based allowlist permissions, timeouts, retries, and graceful fallback
- **SQLite Session Management & Audit Trail** (`app/storage.py`) preserving multi-turn conversation history, merged structured requirements, proposal lifecycle, and sanitized audit logs
- **Built-in Interactive Web UI** (`static/index.html`) consuming the exact REST API contract (zero frontend build step)
- **End-to-End Integration Tests & Demo Scenarios** (`tests/`, `data/scenarios.json`, `scripts/run_demo.py`)
- **GitHub Actions CI Workflow** ([day27-ci.yml](../.github/workflows/day27-ci.yml)) running Ruff lint/format, pytest integration tests, demo smoke check, `pip-audit`, compile/import checks, and Docker build validation

> **Scope note:** Out of the box, the assistant runs 100% locally and deterministically (`RAG_BACKEND=local`, `LLM_PROVIDER=local`) with zero external API keys required, while still executing a **real stdio MCP server subprocess**, **real LangGraph `StateGraph` orchestration**, **real SQLite persistence**, and **real FastAPI HTTP flows**. Optional `chroma`, `ollama`, `groq`, and `openai` modes are configurable in `.env`. The knowledge base is illustrative—always verify product details against official NICE CXone docs.

## Architecture at a Glance

```mermaid
flowchart LR
    UI[Web UI / External Client] --> API[FastAPI REST API]
    API --> DB[(SQLite: sessions, messages, proposals, audit)]
    API --> LG[LangGraph StateGraph Orchestrator]
    LG --> GUARD[Guardrail & PII Redaction]
    LG --> RAG[Trust-Aware RAG Pipeline]
    LG --> MCP[Stdio MCP Server: 4 CXone Tools]
    LG --> SYN[Solution Drafter + Optional LLM]
    API --> REV[Human Review Gate: draft -> approved/rejected]
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full LangGraph topology, sequence diagram, and fallback matrix.

## Quick Start (Windows PowerShell)

From the repository root using the shared `.venv312` environment (which already has FastAPI, LangGraph, MCP, pypdf, and httpx installed):

```powershell
Set-Location 'Day-27–Capstone_Integration_Building_an_End-to-End_AI_Solution'
..\.venv312\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8027 --reload
```

Then open:
- **Interactive UI:** <http://127.0.0.1:8027/>
- **Swagger OpenAPI Docs:** <http://127.0.0.1:8027/docs>
- **ReDoc:** <http://127.0.0.1:8027/redoc>

*(Alternative isolated setup)*: create a fresh Python 3.12 venv and run `pip install -r requirements-dev.txt`.

## Running Tests & Demo

```powershell
# Run the full integration test suite (works with unittest or pytest)
..\.venv312\Scripts\python.exe -m unittest discover -s tests -v

# Run the automated 4-scenario + fault-injection + guardrail demo
..\.venv312\Scripts\python.exe scripts\run_demo.py
```

## GitHub Actions CI

The [Day-27 CI workflow](../.github/workflows/day27-ci.yml) runs on pull requests and pushes to `main` touching this folder or the workflow file (and supports manual `workflow_dispatch`):

1. **`quality` (Python 3.12):** installs `requirements-dev.txt`, runs `ruff check` and `ruff format --check`, runs `pytest -v` (all 20 integration tests including live stdio MCP), runs `python scripts/run_demo.py`, runs `pip-audit -r requirements.txt`, and verifies `compileall` + FastAPI import.
2. **`docker`:** runs `docker build -t day27-cxone-capstone:ci .` after `quality` passes.

## 10 Hands-On Steps & Deliverables Map

| Step | Concept | Implementation |
| --- | --- | --- |
| 1 | Requirement Intake | `POST /api/v1/requirements/intake` + `extract_structured_requirements()` |
| 2 | Knowledge Retrieval (RAG) | `app/rag.py` + `data/knowledge_base.json` + `/api/v1/documents*` |
| 3 | Agent Orchestration (LangGraph) | `app/graph.py` (`StateGraph`, `MemorySaver`, conditional edges) |
| 4 | MCP Tool Integration | `mcp_server/cxone_mcp_server.py` + `app/mcp_client.py` + `/api/v1/mcp/*` |
| 5 | Solution Drafting & Review | `app/synthesizer.py` + `/api/v1/solutions/generate` + `/decision` |
| 6 | UI / API Contract | `app/schemas.py` + `static/index.html` + [docs/UI_API_CONTRACT.md](docs/UI_API_CONTRACT.md) |
| 7 | Session Management | `app/storage.py` (SQLite) + `/api/v1/sessions*` + `/api/v1/assistant/chat` |
| 8 | Error Handling & Fallbacks | `app/errors.py` + global exception handlers + `X-Demo-Fault` demo mode |
| 9 | End-to-End Integration Testing | `tests/` + verified report in [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) |
| 10 | Demo Preparation | `data/scenarios.json` + `scripts/run_demo.py` + [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) |

## Repository Structure

```text
Day-27–Capstone_Integration_Building_an_End-to-End_AI_Solution/
├── app/
│   ├── config.py          # Environment-driven Settings
│   ├── errors.py          # Domain exceptions, prompt-injection & PII guardrails
│   ├── graph.py           # Stateful LangGraph orchestrator + Mermaid export
│   ├── main.py            # FastAPI app, middleware, exception handlers, routes
│   ├── mcp_client.py      # Resilient stdio MCP client + role-based policy
│   ├── rag.py             # Trust-aware TF-IDF / optional ChromaDB RAG pipeline
│   ├── schemas.py         # Strict Pydantic v2 UI/API contracts
│   ├── storage.py         # Thread-safe SQLite session/proposal/audit store
│   └── synthesizer.py     # Requirement extractor + grounded solution drafter
├── mcp_server/
│   └── cxone_mcp_server.py  # Standalone FastMCP/MCPServer stdio tool server
├── data/
│   ├── knowledge_base.json  # 10 trusted CXone docs + 1 untrusted test fixture
│   └── scenarios.json       # 4 demo scenarios (retail, healthcare, finserv, vague)
├── static/
│   └── index.html           # Built-in single-page interactive Web UI
├── tests/
│   ├── test_intake_and_schemas.py
│   ├── test_rag_pipeline.py
│   ├── test_mcp_integration.py
│   └── test_e2e_workflow.py
├── scripts/
│   └── run_demo.py          # Automated end-to-end demo runner
├── docs/
│   ├── ARCHITECTURE.md
│   ├── UI_API_CONTRACT.md
│   ├── DEMO_GUIDE.md
│   └── TEST_RESULTS.md
├── Dockerfile
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
└── .env.example
```

## Reference Alignment

Inspired by:
- [FutureSmart AI Agent](https://agent.futuresmart.ai/) — enterprise RAG + multi-stage workflow + deployable assistant pattern
- [PradipNichite / LangGraph FastAPI Integration](https://github.com/PradipNichite/Youtube-Tutorials/tree/main/LangGraph%20FastAPI%20Integration) — FastAPI exposing a LangGraph RAG agent with session management, chat history persistence, and document add/list/delete endpoints
- Previous program deliverable: [Day 26 System Design](<../Day-26–System_Design-Architecting_ Enterprise-Ready_AI_Solutions/README.md>)
