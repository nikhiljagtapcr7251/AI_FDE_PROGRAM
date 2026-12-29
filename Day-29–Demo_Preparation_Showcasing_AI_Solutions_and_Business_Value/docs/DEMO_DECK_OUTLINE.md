# 12-Slide Presentation Deck Outline

Interactive browser deck: [presentation/DEMO_DECK.html](../presentation/DEMO_DECK.html)  
*(Arrow keys / Space to navigate, `F` for fullscreen, built-in 10-minute presenter timer.)*

| Slide | Time | Title | Key Points |
| --- | --- | --- | --- |
| 1 | `0:00–0:20` | **CXone Implementation Assistant** | Day 29 Capstone Demo • Live Ollama (`gemma4:latest` + `embeddinggemma:latest`), SQLite, LangGraph, MCP, FastAPI |
| 2 | `0:20–0:45` | **The Business Problem** | Fragmented discovery notes, slow manual design drafting (4–6 hrs), missed compliance checks, ungrounded assumptions |
| 3 | `0:45–1:00` | **Solution Overview** | Unified intake → grounded RAG → MCP checklists → AI-drafted proposal → human approval gate (never auto-mutates CXone) |
| 4 | `1:00–1:50` | **High-Level Architecture** | FastAPI + SQLite + LangGraph + Ollama (`gemma4` & `embeddinggemma`) + stdio MCP server + Web UI |
| 5 | `1:50–2:30` | **LangGraph Stateful Workflow** | 8 nodes, `MemorySaver`, 3 conditional paths (`draft`, `needs_clarification`, `blocked`/`degraded`) |
| 6 | `2:30–3:00` | **Security & MCP Boundaries** | Trust-aware RAG filtering, card/key redaction across all fields, RBAC MCP allowlist, immutable human review gate |
| 7 | `3:00–6:00` | **Live Demo Walkthrough** | Retail Voice/CRM + Approval → FinServ Multi-Turn → Clarification Loop → Injection Block → MCP Outage Fallback |
| 8 | `6:00–7:00` | **Testing, Defects & Reliability** | Before `5/12` → After `12/12` probe, `22/22` Day-28 QA, `20/20` Day-27 regression, `6` real defects fixed (`DEF-01`..`DEF-06`) |
| 9 | `7:00–8:00` | **Individual Technical Contributions** | End-to-end engineering ownership mapped to commits `f351e7b6`, `f8d9beba`, and Day 29 live integration |
| 10 | `8:00–8:50` | **Business Value & Live Metrics** | Real measured rehearsal latencies (`embeddinggemma` + `gemma4` + MCP + SQLite), `$0/token` local demo cost, time-saved estimate |
| 11 | `8:50–9:25` | **Known Limitations & Roadmap** | Honest readiness verdict (**Ready for Demo**), production requirements (OIDC, Postgres, ML guardrails, Streamable HTTP MCP) |
| 12 | `9:25–10:00` | **Q&A & Live Sandbox** | Links to live Web UI, Swagger `/docs`, GitHub Actions CI (`day27/28/29-ci.yml`), and invitation for custom scenario test |
