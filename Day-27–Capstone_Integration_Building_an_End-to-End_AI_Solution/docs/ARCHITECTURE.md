# Architecture — Day 27 Capstone Integration

## 1. How Days 1–26 Come Together

| Curriculum Phase | Day(s) | Applied in Day 27 Capstone |
| --- | --- | --- |
| FastAPI & Validation | Day 3 | REST API with Pydantic v2 contracts (`extra="forbid"`), OpenAPI docs, trace-ID middleware, and uniform `ErrorResponse` handlers |
| Structured Outputs & Context | Days 5–6 | `StructuredRequirement` normalization, multi-turn session merging, intent detection, and data classification |
| RAG Ingestion & Retrieval | Days 7–11 | Trust-aware RAG pipeline (`app/rag.py`) with text/PDF upload, chunking, TF-IDF cosine + optional ChromaDB vector backend, and citation scoring |
| LangGraph Workflows | Days 12–14 | Stateful `StateGraph` (`app/graph.py`) with `MemorySaver` checkpointer, conditional routing (`clarification_node` vs. retrieval, `safe_fallback`), and human review gate |
| MCP Integration | Days 15–16 | Standalone stdio MCP server (`mcp_server/cxone_mcp_server.py`) exposing 4 read-only CXone tools consumed via `ClientSession` + `stdio_client` |
| Multi-Agent Orchestration | Days 17–18 | Explicit bounded workflow stages: guardrail check, requirement analyst, knowledge retriever, MCP tool executor, solution drafter, and quality validator |
| Observability & Evaluation | Days 19–20 | Correlation `X-Trace-ID`, per-node LangGraph execution timings, MCP call telemetry, SQLite audit logs, and automated end-to-end integration tests |
| Security & Guardrails | Days 21–22 | Prompt-injection blocking, secret/card redaction, untrusted-document exclusion, role-based MCP tool allowlist, and immutable human-approval gate |
| Reliability & Delivery | Days 23–26 | Timeouts, bounded retries, graceful degradation fallbacks (`X-Demo-Fault`), Dockerfile, and alignment with Day-26 HLD/LLD/Threat Model |

## 2. System Context Diagram

```mermaid
flowchart LR
    U[Implementation Engineer / Reviewer] --> UI[Built-in Web UI / External Client]
    UI -->|REST JSON + X-Trace-ID| API[FastAPI Backend: app/main.py]
    API --> STORE[(SQLite: sessions, messages, proposals, audit_logs)]
    API --> GRAPH[LangGraph Orchestrator: app/graph.py]
    GRAPH --> GUARD[Guardrail & Redaction: app/errors.py]
    GRAPH --> RAG[Trust-Aware RAG: app/rag.py]
    RAG --> KB[(CXone Knowledge Base / Uploads)]
    GRAPH --> MCPC[Resilient MCP Client: app/mcp_client.py]
    MCPC -->|stdio JSON-RPC| MCPS[MCP Server: mcp_server/cxone_mcp_server.py]
    GRAPH --> SYN[Solution Synthesizer: app/synthesizer.py]
    SYN -. optional .-> LLM[Ollama / Groq / OpenAI]
    API -. future, separately authorized .-> CX[CXone Tenant Adapter - NOT IMPLEMENTED]
```

> **Safety Boundary:** Approval recorded via `POST /api/v1/solutions/{proposal_id}/decision` updates proposal status only. This capstone never mutates a live CXone tenant.

## 3. LangGraph State & Conditional Routing

```mermaid
flowchart TD
    START([START]) --> G[guardrail_check]
    G -->|continue| A[requirement_analyst]
    G -->|blocked| FB[safe_fallback]
    A -->|needs_clarification=true| C[clarification_node]
    A -->|needs_clarification=false| R[knowledge_retriever]
    R --> M[mcp_tool_executor]
    M --> D[solution_drafter]
    D --> Q[quality_validator]
    Q -->|done| END([END])
    Q -->|retrieval_error & no sources| FB
    C --> END
    FB --> END
```

## 4. End-to-End Request Sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as Web UI / API Client
    participant API as FastAPI
    participant DB as SQLite Store
    participant LG as LangGraph Workflow
    participant RAG as RAG Pipeline
    participant MCP as stdio MCP Server
    actor Reviewer

    User->>UI: Submit CXone brief or follow-up
    UI->>API: POST /api/v1/solutions/generate (or /assistant/chat)
    API->>DB: Load/create session + prior accumulated context
    API->>LG: Invoke compiled graph (thread_id=session_id)
    LG->>LG: guardrail_check -> requirement_analyst
    alt Insufficient context
        LG-->>API: status=needs_clarification + discovery questions
    else Sufficient context
        LG->>RAG: Search trusted CXone docs (filter untrusted)
        RAG-->>LG: Ranked citations + source IDs
        LG->>MCP: Call checklist, boundary validator, doc search
        MCP-->>LG: Typed JSON results (or graceful fallback)
        LG->>LG: solution_drafter -> quality_validator
        LG-->>API: SolutionDraft (status=draft | degraded)
    end
    API->>DB: Persist message, merged requirements, proposal, audit log
    API-->>UI: JSON SolutionDraft + X-Trace-ID header
    Reviewer->>UI: Review citations, checklist, risks
    Reviewer->>API: POST /api/v1/solutions/{id}/decision
    API->>DB: Transition draft/degraded -> approved/rejected (409 on repeat)
    API-->>UI: Updated SolutionDraft with decision record
```

## 5. Proposal Review State Machine

```mermaid
stateDiagram-v2
    [*] --> needs_clarification: Vague brief
    needs_clarification --> draft: Follow-up adds context
    [*] --> draft: Complete brief
    [*] --> degraded: RAG or MCP fallback used
    [*] --> blocked: Guardrail blocked input
    draft --> approved: Human approves
    draft --> rejected: Human rejects
    degraded --> approved: Human approves after review
    degraded --> rejected: Human rejects
    approved --> [*]: Duplicate decision -> 409 Conflict
    rejected --> [*]: Duplicate decision -> 409 Conflict
    blocked --> [*]
```

Approving a proposal updates its status inside SQLite only—it **never** mutates a live CXone tenant.

## 6. Execution Paths Summary

| Path | Resulting `status` | Nodes Executed |
| --- | --- | --- |
| Happy path | `draft` | `guardrail_check` → `requirement_analyst` → `knowledge_retriever` → `mcp_tool_executor` → `solution_drafter` → `quality_validator` |
| Clarification loop | `needs_clarification` | `guardrail_check` → `requirement_analyst` → `clarification_node` |
| Guardrail block | `blocked` | `guardrail_check` → `safe_fallback` |
| Resilient outage | `degraded` | Normal or partial path + `safe_fallback` (`fallback_used=true`) |

## 7. MCP Tool Policy & Execution Flow

```mermaid
flowchart LR
    CALL[Agent or API Tool Request<br/>tool_name + arguments + role] --> AUTH{TOOL_POLICY Allowlist<br/>app/mcp_client.py}
    AUTH -->|unknown tool or unauthorized role| DENY[status=denied<br/>Audit logged, server not invoked]
    AUTH -->|permitted| EN{MCP enabled &<br/>no simulated fault?}
    EN -->|no| FB[status=fallback<br/>Safe local fallback payload]
    EN -->|yes| STDIO[stdio JSON-RPC ClientSession<br/>cxone_mcp_server.py]
    STDIO -->|success| OK[status=ok + typed JSON]
    STDIO -->|timeout / error after retries| FB
```

| MCP Tool | Allowed Roles | Purpose |
| --- | --- | --- |
| `search_cxone_docs` | `viewer`, `engineer`, `architect`, `operator` | Search approved, trusted CXone documents (optional channel filter) |
| `get_document_by_id` | `viewer`, `engineer`, `architect`, `operator` | Fetch a single trusted reference document by `source_id` |
| `get_implementation_checklist` | `engineer`, `architect`, `operator` | Generate phase-filtered checklist tailored to channels & compliance |
| `validate_integration_boundary` | `engineer`, `architect`, `operator` | Compute security risk tier and required integration controls |

## 8. GitHub Actions CI Workflow

Defined in [`.github/workflows/day27-ci.yml`](../../.github/workflows/day27-ci.yml):

```mermaid
flowchart LR
    T[Push / PR touching Day-27<br/>or workflow_dispatch] --> Q[Job: quality on Python 3.12]
    Q --> Q1[Install requirements-dev.txt]
    Q1 --> Q2[ruff check + ruff format --check]
    Q2 --> Q3[pytest -v: 20 integration tests]
    Q3 --> Q4[python scripts/run_demo.py]
    Q4 --> Q5[pip-audit -r requirements.txt]
    Q5 --> Q6[compileall + import app check]
    Q6 --> D[Job: docker<br/>docker build -t day27-cxone-capstone:ci .]
```

## 9. Graceful Degradation & Error Matrix

| Failure Mode | Detection | System Behavior | API Status |
| --- | --- | --- | --- |
| Invalid payload / extra fields | Pydantic v2 validation | Uniform `ErrorResponse` with `VALIDATION_ERROR` | `422` |
| Prompt injection / bypass attempt | `inspect_input_safety` | Blocked safely in `guardrail_check` -> `safe_fallback` (or `400` on intake) | `200 (blocked)` / `400` |
| RAG retrieval outage | `RetrievalError` | Workflow routes to `safe_fallback`, sets `fallback_used=True`, `status="degraded"` | `201` / `200` |
| MCP server outage / timeout | Timeout / process error | Returns safe fallback checklist/boundary note; workflow continues with `status="degraded"` | `201` / `200` |
| Unauthorized / unknown MCP tool | `TOOL_POLICY` allowlist | Denied before invoking MCP server; recorded in audit log | `200 (denied)` |
| LLM provider unavailable | Exception / missing API key | Falls back automatically to deterministic grounded synthesizer | `201` / `200` |
| Duplicate review decision | State check (`draft`/`degraded`) | Rejects mutation cleanly with `INVALID_PROPOSAL_STATE` | `409` |
| Missing session / proposal / doc | Store lookup | Uniform `ErrorResponse` (`*_NOT_FOUND`) | `404` |
