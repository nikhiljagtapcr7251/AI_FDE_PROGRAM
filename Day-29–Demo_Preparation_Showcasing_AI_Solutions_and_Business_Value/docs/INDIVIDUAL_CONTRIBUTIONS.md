# Individual Technical Contributions Evidence

*(Designed for solo presentation; add additional rows if presenting with teammates.)*

## Primary Contributor — Capstone End-to-End Owner

| Day / Milestone | Component Built | Key Files / Evidence | Engineering Challenge Solved |
| --- | --- | --- | --- |
| **Day 26 — System Design** | HLD, LLD, Sequence, Threat Model, Cost/Latency | `Day-26/HLD.md`, `LLD.md`, `THREAT_MODEL.md`, `day26-ci.yml` | Defined strict trust boundaries and human-approval gate before writing integration code |
| **Day 27 — Capstone Integration** (`f351e7b6`) | FastAPI REST API, Pydantic v2 UI/API contracts, built-in Web UI, Dockerfile | `Day-27/app/main.py`, `schemas.py`, `static/index.html`, `Dockerfile`, `day27-ci.yml` | Unified Days 1–26 behind uniform `ErrorResponse`, `X-Trace-ID`, and OpenAPI docs |
| **Day 27 — LangGraph Orchestration** (`f351e7b6`) | Stateful 8-node `StateGraph` with `MemorySaver` & conditional routing | `Day-27/app/graph.py` | Routed incomplete briefs to `clarification_node`, threats/outages to `safe_fallback` |
| **Day 27 — RAG Pipeline & MCP Server** (`f351e7b6`) | Trust-aware RAG (CRUD + PDF/txt upload) & standalone stdio MCP server | `Day-27/app/rag.py`, `mcp_server/cxone_mcp_server.py`, `app/mcp_client.py` | Added RBAC allowlist, untrusted-doc filtering, timeouts, retries, and graceful fallback |
| **Day 27 — Persistence & Audit** (`f351e7b6`) | Thread-safe SQLite session, message, proposal, and audit store | `Day-27/app/storage.py` | Preserved multi-turn context accumulation and immutable `draft → approved/rejected` lifecycle |
| **Day 28 — Validation & Defect Fixes** (`f8d9beba`) | QA suite (22 tests), 12-check defect probe, resolved 6 real defects | `Day-28/tests/`, `docs/DEFECT_LOG.md`, `reports/probe_{before,after}_fixes.json`, `day28-ci.yml` | Caught & fixed `DEF-01` (Critical list-field injection), `DEF-02` (PII redaction), `DEF-03` (HTTP 500 upload crash), `DEF-04` (paraphrased injection), `DEF-05` (indirect upload injection), `DEF-06` (duplicate SSO) |
| **Day 29 — Live Local AI Demo** | Real Ollama LLM (`gemma4:latest`) + dense embeddings (`embeddinggemma:latest`) + persistent SQLite DB + interactive deck + live rehearsal | `Day-27/app/rag.py` (`ollama` backend), `synthesizer.py` (`think=False`), `Day-29/scripts/`, `presentation/DEMO_DECK.html`, `reports/live_rehearsal_report.json` | Replaced offline-only defaults for live showcase while preserving deterministic CI fallback |

## Verification Evidence

- Git commits: `f7fed870` (Day 26) → `f351e7b6` (Day 27) → `f8d9beba` (Day 28) → Day 29
- Automated tests: `20/20` Day-27 integration + `22/22` Day-28 QA + `12/12` defect probe + Day-29 asset checks
- Live rehearsal evidence: [reports/live_rehearsal_report.json](../reports/live_rehearsal_report.json)
