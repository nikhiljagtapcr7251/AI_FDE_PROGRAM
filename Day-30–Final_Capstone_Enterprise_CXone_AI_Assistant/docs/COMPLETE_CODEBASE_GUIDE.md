# Complete Codebase Guide — Day 30 Final Capstone

Every single file, diagram, design strategy, and runtime flow inside **`Day-30–Final_Capstone_Enterprise_CXone_AI_Assistant`** explained from first principles.

---

## Table of Contents

1. [Visual Architecture & Workflow Diagrams](#1-visual-architecture--workflow-diagrams)
   - High-Level System Architecture
   - Module Dependency Map
   - LangGraph Stateful Agent Workflow
   - End-to-End Request & Approval Sequence
   - SQLite Database ER Diagram
   - Circuit Breaker State Machine
   - Proposal Review State Machine
   - MCP Security & Tool Policy Flow
   - GitHub Actions CI Pipeline
2. [Core Engineering Strategies & Why We Used Them](#2-core-engineering-strategies--why-we-used-them)
3. [File-by-File Deep Dive (Every File Explained)](#3-file-by-file-deep-dive)
   - [Root Configuration, Container & Project Files](#31-root-configuration-container--project-files)
   - [`app/` — Backend Core (12 Files)](#32-app--backend-core)
   - [`mcp_server/` — Standalone MCP Tool Server (2 Files)](#33-mcp_server--standalone-mcp-tool-server)
   - [`data/` — Knowledge, Scenarios, Evaluation & Vector Cache (4 Files)](#34-data--knowledge-scenarios-evaluation--vector-cache)
   - [`static/` & `presentation/` — UI & Interactive Deck (2 Files)](#35-static--presentation--ui--interactive-deck)
   - [`scripts/`, `tests/`, `reports/`, `docs/` & CI](#36-scripts-tests-reports-docs--ci)

---

## 1. Visual Architecture & Workflow Diagrams

### 1.1 High-Level System Architecture

```mermaid
flowchart LR
    U[User / Reviewer] --> UI[Web UI: static/index.html]
    EXT[External API Client / Swagger] --> API
    UI -->|REST JSON + X-Trace-ID + optional X-API-Key| API[FastAPI Gateway: app/main.py]

    API --> MET[MetricsCollector<br/>app/reliability.py]
    API --> DB[(SQLite DB<br/>data/cxone_day30.db<br/>app/storage.py)]
    API --> EVAL[Golden Eval Harness<br/>app/evaluation.py]
    API --> LG[LangGraph StateGraph<br/>app/graph.py]

    LG --> G[Guardrails & PII Redaction<br/>app/errors.py]
    LG --> RAG[Trust-Aware RAG Pipeline<br/>app/rag.py]
    RAG --> KB[(knowledge_base.json<br/>+ uploaded docs)]
    RAG -. dense 768-dim .-> EMB[Ollama embeddinggemma:latest<br/>+ ollama_vectors.json cache]

    LG --> MCPC[Resilient MCP Client<br/>app/mcp_client.py + CircuitBreaker]
    MCPC -->|stdio JSON-RPC| MCPS[MCP Server<br/>mcp_server/cxone_mcp_server.py]

    LG --> SYN[Synthesizer<br/>app/synthesizer.py]
    SYN -. optional LLM .-> LLM[Ollama gemma4:latest<br/>or Groq / OpenAI]

    API --> REV[Human Review Gate<br/>POST /solutions/{id}/decision]
    REV -. NOT IMPLEMENTED<br/>future authz boundary .-> CX[Live NICE CXone Tenant]
```

### 1.2 Python Module Dependency Map

```mermaid
flowchart TD
    MAIN[app/main.py] --> CFG[app/config.py]
    MAIN --> ERR[app/errors.py]
    MAIN --> SCH[app/schemas.py]
    MAIN --> DB[app/storage.py]
    MAIN --> RAG[app/rag.py]
    MAIN --> MCPC[app/mcp_client.py]
    MAIN --> REL[app/reliability.py]
    MAIN --> EVAL[app/evaluation.py]
    MAIN --> GRAPH[app/graph.py]
    MAIN --> SYN[app/synthesizer.py]

    GRAPH --> CFG
    GRAPH --> ERR
    GRAPH --> SCH
    GRAPH --> RAG
    GRAPH --> MCPC
    GRAPH --> SYN

    EVAL --> GRAPH
    EVAL --> SCH

    MCPC --> REL
    MCPC --> SCH
    MCPC -. spawns subprocess .-> MCPS[mcp_server/cxone_mcp_server.py]

    RAG --> ERR
    RAG --> SCH
    SYN --> CFG
    SYN --> SCH
    DB --> SCH
```

Notice the **clean acyclic architecture**: `schemas.py`, `errors.py`, `config.py`, and `reliability.py` are pure leaf foundations; `main.py` is the composition root that wires everything together.

### 1.3 LangGraph Stateful Agent Workflow (`app/graph.py`)

```mermaid
flowchart TD
    START([START]) --> GC["guardrail_check<br/>(Scans raw_message + ALL explicit_intake list fields)"]
    GC -->|guardrail_allowed = false| FB["safe_fallback<br/>(status=blocked or degraded)"]
    GC -->|guardrail_allowed = true| RA["requirement_analyst<br/>(Merge prior session + regex entity extraction)"]

    RA -->|needs_clarification = true| CL["clarification_node<br/>(status=needs_clarification + discovery questions)"]
    RA -->|needs_clarification = false| KR["knowledge_retriever<br/>(Trust-aware RAG: Ollama / Chroma / TF-IDF)"]

    KR --> MT["mcp_tool_executor<br/>(Calls 3 MCP tools via CircuitBreaker)"]
    MT --> SD["solution_drafter<br/>(Grounded templates + optional gemma4 summary)"]
    SD --> QV["quality_validator<br/>(Citation integrity, safety flags, fallback notes)"]

    QV -->|retrieval_error & no sources| FB
    QV -->|valid| END([END])
    CL --> END
    FB --> END
```

### 1.4 End-to-End Request & Human Approval Sequence

```mermaid
sequenceDiagram
    actor Engineer
    participant UI as Web UI / Swagger
    participant API as FastAPI (main.py)
    participant DB as SQLite (storage.py)
    participant LG as LangGraph (graph.py)
    participant RAG as RAG (rag.py)
    participant MCP as MCP Server (stdio)
    participant LLM as Ollama (gemma4:latest)
    actor Reviewer

    Engineer->>UI: Submit CXone brief / follow-up
    UI->>API: POST /api/v1/solutions/generate (+ optional X-API-Key)
    API->>API: Middleware sets X-Trace-ID & checks optional API key
    API->>DB: ensure_session() + load previous accumulated_requirements
    API->>DB: append_message(user, redacted)
    API->>LG: orchestrator.run(thread_id=session_id)
    LG->>LG: guardrail_check -> requirement_analyst
    alt Vague brief (missing >= 2 core facts)
        LG-->>API: status=needs_clarification + open_questions
    else Prompt injection detected
        LG-->>API: status=blocked via safe_fallback
    else Complete brief
        LG->>RAG: search(retrieval_query, channels, include_untrusted=False)
        RAG-->>LG: top_k trusted SourceReference[] + excluded count
        LG->>MCP: checklist + boundary validation + doc search
        MCP-->>LG: Typed JSON (or graceful fallback if OPEN/timeout)
        LG->>LLM: Optional executive summary (think=False)
        LLM-->>LG: Concise grounded summary (or local fallback)
        LG->>LG: quality_validator verifies citations & flags
        LG-->>API: SolutionDraft (draft | degraded)
    end
    API->>DB: update_session_context() + save_proposal() + audit_log()
    API->>API: metrics.record_workflow(duration, status, node traces)
    API-->>UI: SolutionDraft JSON + X-Trace-ID header
    Reviewer->>UI: Inspect citations, checklist, risks
    Reviewer->>API: POST /api/v1/solutions/{id}/decision
    API->>DB: draft/degraded -> approved/rejected (409 on repeat)
    API-->>UI: Updated SolutionDraft
```

### 1.5 SQLite Database ER Diagram (`app/storage.py`)

```mermaid
erDiagram
    SESSIONS ||--o{ MESSAGES : has
    SESSIONS ||--o{ PROPOSALS : generates
    SESSIONS ||--o{ AUDIT_LOGS : logs

    SESSIONS {
        text session_id PK
        text title
        text created_at
        text updated_at
        int turn_count
        text accumulated_json
    }
    MESSAGES {
        int id PK
        text session_id FK
        text role
        text content
        text metadata_json
        text created_at
    }
    PROPOSALS {
        text proposal_id PK
        text session_id FK
        text status
        text proposal_json
        text decision_json
        text created_at
        text updated_at
    }
    AUDIT_LOGS {
        int id PK
        text trace_id
        text session_id
        text action
        text status
        text details_json
        text created_at
    }
```

### 1.6 Circuit Breaker State Machine (`app/reliability.py`)

```mermaid
stateDiagram-v2
    [*] --> closed
    closed --> open: consecutive_failures >= failure_threshold (default 3)
    open --> open: request fast-rejected (total_short_circuits++)
    open --> half_open: elapsed >= cooldown_seconds (default 30s)
    half_open --> closed: probe request succeeds
    half_open --> open: probe request fails
```

### 1.7 Proposal Review State Machine

```mermaid
stateDiagram-v2
    [*] --> needs_clarification: Vague brief
    needs_clarification --> draft: Follow-up merges missing details
    [*] --> draft: Complete brief
    [*] --> degraded: RAG/MCP/LLM fallback used
    [*] --> blocked: Guardrail blocked input
    draft --> approved: Human approves
    draft --> rejected: Human rejects
    degraded --> approved: Human approves after review
    degraded --> rejected: Human rejects
    approved --> [*]: Repeat decision -> 409 Conflict
    rejected --> [*]: Repeat decision -> 409 Conflict
    blocked --> [*]: Approval blocked -> 409 Conflict
```

### 1.8 MCP Security & Tool Policy Flow (`app/mcp_client.py`)

```mermaid
flowchart LR
    REQ[Tool Call Request<br/>tool_name + arguments + role] --> POL{TOOL_POLICY Allowlist}
    POL -->|Unknown tool or role denied| DENY[status=denied<br/>Audit logged; subprocess NOT spawned]
    POL -->|Allowed| BRK{Circuit Breaker<br/>allow_request?}
    BRK -->|OPEN| FB[status=fallback<br/>Safe local payload]
    BRK -->|CLOSED / HALF_OPEN| STD[Spawn stdio ClientSession<br/>cxone_mcp_server.py]
    STD -->|Valid JSON response| OK[record_success -> status=ok]
    STD -->|Timeout / error after retries| FAIL[record_failure -> status=fallback]
```

### 1.9 GitHub Actions CI Pipeline (`.github/workflows/day30-ci.yml`)

```mermaid
flowchart LR
    EV[Push / PR touching Day-30<br/>or workflow_dispatch] --> Q[Job: quality on Python 3.12]
    Q --> S1[Install requirements-dev.txt]
    S1 --> S2[ruff check + ruff format --check]
    S2 --> S3[pytest -v: 8 unified tests]
    S3 --> S4[pip-audit -r requirements.txt]
    S4 --> S5[compileall + FastAPI import check]
    S5 --> D[Job: docker<br/>docker build -t day30-cxone-final-capstone:ci .]
```

---

## 2. Core Engineering Strategies & Why We Used Them

| Strategy | How It Is Implemented | Why It Matters |
| --- | --- | --- |
| **Strict API Contracts First** | Pydantic v2 with `extra="forbid"`, trimming validators, bounds, uniform `ErrorResponse` handlers | Stops invalid payloads early; keeps UI and backend perfectly synchronized |
| **3-Tier Graceful RAG Fallback** | `ollama` (`embeddinggemma:latest` 768-dim dense vectors + persistent JSON cache) → `chroma` (optional vector DB) → `local` (zero-dep TF-IDF cosine similarity) | Real semantic accuracy locally, instant deterministic offline mode for CI & tests |
| **Trust-Aware Retrieval** | Every doc carries `trusted: bool`; untrusted docs are excluded **before** embedding and ranking, plus uploaded docs are scanned for indirect prompt injection | Stops RAG poisoning (`untrusted-external-snippet-v0`) from reaching the LLM |
| **Hybrid Deterministic + Generative Synthesis** | Structured recommendations, architecture, phases, and citations are composed deterministically from verified evidence; LLM (`gemma4:latest` with `think=False`, or Groq/OpenAI) writes the concise executive summary | Eliminates fabricated citation IDs while delivering natural executive prose |
| **Defense-in-Depth Guardrails** | Direct, paraphrased, and indirect prompt-injection regexes + card/API-key redaction run across **`raw_message`, `business_context`, AND every structured list field** (`goals`, `constraints`, `requirements`, etc.) + uploaded files | Fixes `DEF-01`, `DEF-02`, `DEF-04`, and `DEF-05` — no side-door bypasses |
| **Word-Boundary Entity Extraction** | Regex `\b...\b` matching in `synthesizer.py` + SSO deduplication | Fixes `DEF-06` (`Okta SSO` ≠ duplicate `Enterprise SSO`) and `OBS-02` (`"erp"` inside `"Enterprise SSO"` ≠ `"ERP Order API"`) |
| **Read-Only RBAC MCP Boundary** | All 4 MCP tools are read-only and gated by `TOOL_POLICY` allowlist before spawning the stdio subprocess | Protocol alone does not grant authority — least privilege enforced server-side |
| **Resilience via Circuit Breaker + Retry + Fallback** | `CircuitBreaker` (`closed → open → half_open`) wraps MCP calls; bounded retries + explicit timeouts + safe degraded payloads | Prevents cascading timeouts when an external dependency goes down |
| **Dual Persistence Strategy** | LangGraph `MemorySaver` manages in-turn graph state per `thread_id`; SQLite (`WAL`-safe `RLock` wrapper) durably persists sessions, messages, proposals, and audit logs | Multi-turn context survives restarts; proposals stay auditable |
| **Human-in-the-Loop Governance** | `human_approval_required: Literal[True] = True`; state transitions locked to `draft/degraded → approved/rejected` (`409` on repeat or `blocked`/`needs_clarification`) | AI drafts designs; humans approve them; zero autonomous CXone mutations |
| **Observability by Default** | Middleware attaches `X-Trace-ID`; every LangGraph node logs `duration_ms` & status; `MetricsCollector` computes live P50/P95; sanitized `audit_logs` table | Instant debugging, latency profiling, and compliance traceability |
| **Built-in Automated Evaluation** | `POST /api/v1/eval/run` executes `data/eval_dataset.json` measuring status accuracy, groundedness, source recall, checklist coverage, classification & zero false-positive systems | Catches regressions quantitatively instead of relying on manual vibes |

---

## 3. File-by-File Deep Dive

### 3.1 Root Configuration, Container & Project Files

| File | What It Is & What's Inside | Strategy / Role |
| --- | --- | --- |
| `README.md` | Entry-point overview, 1-command launch, complete Day 1–30 traceability matrix, and cheat sheet | Makes the project self-explanatory for reviewers and interviewers |
| `.env.example` | Annotated template of every runtime env var (`APP_PORT=8030`, `RAG_BACKEND`, `LLM_PROVIDER`, `OLLAMA_*`, `CIRCUIT_BREAKER_*`, `REQUIRE_API_KEY`, `PROMPT_VERSION`) | Clean 12-factor configuration; zero hardcoded secrets |
| `.gitignore` | Excludes `.venv`, `__pycache__`, `.env`, `*.db*`, `data/vector_cache/`, `data/uploads/`, `reports/qa_probe_latest.json` | Prevents committing secrets, local DBs, or cache noise |
| `.dockerignore` | Excludes dev/test/doc/cache folders from Docker build context | Keeps container image lean and fast to build |
| `pyproject.toml` | Unified `pytest` (`testpaths`, `pythonpath`, `-v`) and `ruff` (`py312`, `line-length=88`, rules `E,F,I,UP,B`) config | Single source of truth for linting, formatting, and testing |
| `requirements.txt` | Core runtime dependencies (`fastapi`, `uvicorn`, `pydantic`, `python-dotenv`, `python-multipart`, `httpx`, `langgraph`, `langchain-core`, `mcp`, `ollama`, `pypdf`) | Minimal, pinned major ranges for predictable installs and `pip-audit` |
| `requirements-dev.txt` | Includes `-r requirements.txt` plus `pip-audit`, `pytest`, `ruff` | Separates dev/CI tooling from production runtime image |
| `Dockerfile` | `python:3.12-slim` image copying `app/`, `mcp_server/`, `data/`, `static/`, exposing `8030`, with built-in HTTP `HEALTHCHECK` | Reproducible container packaging (Day 24) |
| `compose.yaml` | Docker Compose service exposing `8030:8030`, mounting `./data:/app/data`, mapping `host.docker.internal` so the container can talk to host Ollama | One-command containerized deployment with persistent local DB |

---

### 3.2 `app/` — Backend Core

#### `app/__init__.py`
Package marker for the `app` Python package with module docstring.

#### `app/config.py`
- **Inside:** Frozen `@dataclass Settings` reading all environment variables (via `python-dotenv` loading `.env`) with safe local defaults (`app_port=8030`, `prompt_version="v2.0"`, `ollama_model="gemma4:latest"`, `ollama_embedding_model="embeddinggemma:latest"`, `circuit_breaker_threshold=3`, `require_api_key=False`), plus `get_settings()`.
- **How it works:** Centralizes paths relative to `PROJECT_ROOT = Path(__file__).resolve().parents[1]` so scripts work cleanly from any cwd.

#### `app/schemas.py`
- **Inside:** All Pydantic v2 request/response contracts grouped by capability:
  - System/Error: `ErrorResponse`, `HealthResponse`
  - Intake: `RequirementIntakeRequest`, `StructuredRequirement`, `RequirementIntakeResponse`
  - RAG/Docs: `DocumentCreateRequest` (regex `source_id` preventing traversal), `DocumentRecord`, `DocumentListResponse`, `DocumentSearchRequest`, `SourceReference`, `DocumentSearchResponse`
  - MCP: `MCPToolInfo`, `MCPToolListResponse`, `MCPToolCallRequest`, `MCPToolCallResult`
  - Solutions/Workflow: `RecommendationItem`, `ArchitectureComponent`, `PhasePlanItem`, `ChecklistItem`, `WorkflowNodeTrace`, `ValidationFinding`, `DecisionRequest`, `DecisionRecord`, `SolutionDraft`, `AssistantChatRequest`
  - Sessions/Audit: `SessionCreateRequest`, `SessionSummary`, `ChatMessageRecord`, `AuditLogRecord`, `SessionDetail`, `SessionListResponse`
- **Strategy:** `ConfigDict(extra="forbid")` rejects unknown keys; custom `@field_validator` methods trim whitespace, deduplicate case-insensitively, reject blank items, and enforce max lengths.

#### `app/errors.py`
- **Inside:**
  - Domain exception hierarchy: `CapstoneError` → `NotFoundError (404)`, `ConflictError (409)`, `RetrievalError (503)`, `MCPUnavailableError (503)`.
  - Guardrail regexes `_PROMPT_INJECTION_PATTERNS` (covering `ignore`/`disregard`/`forget` prior instructions, `override system/developer prompt`, `reveal/print/show/output hidden instructions/api keys`, `exfiltrate`, `you are now dan`, `disable auth/security`, `bypass/skip approval`, `dump passwords`).
  - Secret/PII regexes `_SECRET_PATTERNS` (`sk-...`, `gsk_...`, 13–16 digit payment cards) and `_EMAIL_PATTERN`.
  - `inspect_input_safety(text, max_chars)` returning `GuardrailResult(allowed, reason, flags, redacted_text)`.
  - `redact_for_log(text, max_len)` for safe persistence/logging.
- **Strategy:** Fail-closed on injection attempts, redact-in-place on accidental secrets/card numbers.

#### `app/reliability.py` *(New in Day 30)*
- **Inside:**
  - `CircuitBreaker`: thread-safe (`RLock`) state machine with `allow_request()`, `record_success()`, `record_failure()`, `reset()`, and `snapshot()`. Transitions `closed → open` after `failure_threshold` failures, `open → half_open` after `cooldown_seconds`, and back to `closed` on success.
  - `MetricsCollector`: bounded ring-buffer (`max_samples=500`) recording workflow status counts, fallback/blocked totals, overall P50/P95/max latencies, and per-node average/P95 latencies.
- **Strategy:** Prevents cascading waits during outages and delivers instant observability without external Prometheus/Grafana setup.

#### `app/storage.py`
- **Inside:** `CapstoneStore` wrapping Python's built-in `sqlite3` with `threading.RLock()` and a transactional `_connect()` context manager (`PRAGMA foreign_keys = ON` for cascading deletes!).
- **Tables:** `sessions`, `messages`, `proposals`, `audit_logs`.
- **Methods:** `create_session`, `ensure_session`, `get_session_summary`, `list_sessions`, `get_session_detail`, `delete_session`, `append_message`, `update_session_context`, `save_proposal`, `get_proposal`, `list_proposals`, `update_proposal_decision`, `record_audit`, `list_audit_logs`, `counts`.
- **Strategy:** Parameterized SQL placeholders (`?`) on every query prevent SQL injection; JSON columns store rich structured Pydantic payloads cleanly.

#### `app/rag.py`
- **Inside:**
  - Helpers: `tokenize()` (lowercase + stop-word removal), `chunk_text()` (sliding window with overlap), `extract_text_from_upload()` (`.pdf` via `pypdf`, `.txt`, `.md`, `.json`).
  - `RAGPipeline`: supports **3 backends** (`ollama`, `chroma`, `local`) with automatic graceful fallback to `local`:
    1. **`ollama` backend:** calls `ollama.Client.embed(model="embeddinggemma:latest")` to produce normalized **768-dim dense vectors**, caches them in `data/vector_cache/ollama_vectors.json` keyed by `(model, version, len(text))` so restarts are fast, and computes cosine similarity + gentle channel overlap boost.
    2. **`chroma` backend:** optional LangChain `Chroma` + `HuggingFaceEmbeddings`.
    3. **`local` backend:** pure-Python normalized **TF-IDF** cosine similarity (`log((1+N)/(1+df))+1` IDF weights + `1+log(tf)` term weights) + channel boost — zero downloads!
  - `_best_excerpt()` extracts the single highest-overlap sentence as the citation excerpt.
  - Trust filtering: excludes `trusted=False` documents unless explicitly requested (`include_untrusted=True`).
- **Strategy:** Hybrid semantic + trust-aware retrieval with zero single point of failure.

#### `app/mcp_client.py`
- **Inside:**
  - `TOOL_POLICY`: RBAC allowlist mapping each of the 4 read-only MCP tool names to `allowed_roles`.
  - `_run_coro_sync()`: safely runs async MCP stdio calls whether or not FastAPI's event loop is already active.
  - `MCPToolClient`: holds a `CircuitBreaker`, enforces `authorize(tool_name, role)` **before** spawning the subprocess, runs `stdio_client` + `ClientSession` with `asyncio.wait_for(..., timeout=...)` and bounded retries (`max_retries`), records breaker success/failure, and emits safe degraded fallback payloads (`_fallback_result`) if disabled, OPEN, fault-injected, or errored.
- **Strategy:** Treats MCP strictly as a transport protocol, enforcing authorization, resilience, and fault isolation in the client host.

#### `app/synthesizer.py`
- **Inside:**
  - Keyword dictionaries (`_CHANNEL_KEYWORDS`, `_SYSTEM_KEYWORDS`, `_COMPLIANCE_KEYWORDS`, `_INTENT_KEYWORDS`).
  - `extract_structured_requirements()`: merges prior session context + explicit `RequirementIntakeRequest` + free-text message, detects channels/systems/compliance/intents using **word-boundary regexes** (`\b...\b`, fixing `OBS-02`!), prevents generic `"Enterprise SSO"` duplication when a specific SSO like `"Okta SSO"` exists (`DEF-06`!), computes `data_classification` (`internal`/`confidential`/`regulated`), flags `needs_clarification` when `>=2` core facts are missing, and builds the `retrieval_query`.
  - `synthesize_solution()`: builds grounded `recommendations`, `architecture_components`, `phased_plan`, typed `ChecklistItem` list (from MCP), `assumptions`, `open_questions`, and `risks` — linking citations strictly to retrieved `source_ids`.
  - `_try_llm_summary()`: optionally calls **local Ollama (`gemma4:latest` with `think=False`)**, Groq, or OpenAI to craft a crisp 2–3 sentence executive summary, falling back silently to the deterministic summary (`fallback_used=True`) on any error.

#### `app/graph.py`
- **Inside:**
  - `CapstoneState(TypedDict, total=False)`: complete shared state schema across nodes.
  - `CapstoneOrchestrator`: compiles `StateGraph(CapstoneState)` with `MemorySaver()` checkpointer keyed by `thread_id = session_id`.
  - **8 explicit nodes:**
    1. `_guardrail_check_node` — inspects `raw_message`, `business_context`, **AND every list field** (`DEF-01`/`DEF-02`).
    2. `_requirement_analyst_node` — runs `extract_structured_requirements()`.
    3. `_clarification_node` — pauses drafting and outputs targeted discovery questions.
    4. `_knowledge_retriever_node` — calls `rag.search(..., include_untrusted=False)`, catching `RetrievalError` gracefully.
    5. `_mcp_tool_executor_node` — calls `get_implementation_checklist`, `validate_integration_boundary`, and `search_cxone_docs`.
    6. `_solution_drafter_node` — runs `synthesize_solution()`.
    7. `_quality_validator_node` — verifies every recommendation citation exists in retrieved `sources`, records safety/untrusted/fallback findings.
    8. `_safe_fallback_node` — emits structured `blocked` or `degraded` response without crashing.
  - **3 conditional routers:** `_route_after_guardrail`, `_route_after_analysis`, `_route_after_validation`.
  - `mermaid_diagram()` exports live compiled topology.

#### `app/evaluation.py` *(New in Day 30)*
- **Inside:** `run_evaluation(orchestrator, dataset_path)` loads `data/eval_dataset.json` and runs each case through the real LangGraph orchestrator, scoring:
  - `status_accuracy`
  - `classification_match`
  - `source_recall` (fraction of expected doc prefixes retrieved)
  - `groundedness` (100% of recommendation citations backed by retrieved trusted sources)
  - `checklist_coverage` (expected MCP checklist IDs present)
  - `no_false_positive_systems` (guards against `DEF-06` & `OBS-02` regressions!)
- Returns per-case breakdown plus aggregated `pass_rate` and averages.

#### `app/main.py`
- **Inside:** Application factory `create_app(custom_settings)` wiring all services into `app.state`, configuring middleware, global exception handlers, static UI mounting, and **27 REST routes**:
  - Middleware: `X-Trace-ID` generation/propagation + optional `X-API-Key` auth guard (`REQUIRE_API_KEY=true`).
  - Exception handlers: uniform `ErrorResponse` for `CapstoneError`, `RequestValidationError` (`422`), `HTTPException`, and unhandled `Exception` (`500`).
  - Route groups: Web UI (`/`), System/Contract (`/health`, `/metrics`, `/reliability/breaker/reset`, `/eval/run`, `/curriculum-map`, `/scenarios`, `/workflow/diagram`, `/audit-logs`, `/contract/summary`), Sessions (`/sessions*`), Intake (`/requirements/intake`), RAG/Docs (`/documents*` incl. `/upload` with indirect-injection screening & `ValidationError → 422`), MCP (`/mcp/tools*`), Workflow/Solutions (`/solutions/generate`, `/assistant/chat`, `/solutions*`, `/solutions/{id}/decision`).

---

### 3.3 `mcp_server/` — Standalone MCP Tool Server

| File | Inside & Strategy |
| --- | --- |
| `mcp_server/__init__.py` | Package marker. |
| `mcp_server/cxone_mcp_server.py` | Standalone stdio JSON-RPC MCP server compatible with **both MCP 1.x (`FastMCP`) and MCP 2.x (`MCPServer`)**. Loads **only `trusted=True`** docs from `data/knowledge_base.json` and exposes 4 narrow, typed, read-only tools: `search_cxone_docs`, `get_document_by_id`, `get_implementation_checklist`, `validate_integration_boundary`. Raises `ToolError` on invalid input. |

---

### 3.4 `data/` — Knowledge, Scenarios, Evaluation & Vector Cache

| File | Inside |
| --- | --- |
| `data/knowledge_base.json` | 10 illustrative trusted CXone implementation docs (discovery, omnichannel routing, IVR/Studio, CRM integration, security/PCI/HIPAA, AI bots, WFM/QM, UAT/cutover, resilience/observability, tenant governance) **+ 1 deliberately poisoned `trusted: false` fixture** (`untrusted-external-snippet-v0`) to prove trust-aware filtering live. |
| `data/scenarios.json` | 4 ready-to-click demo scenarios: `retail-voice-crm`, `healthcare-hipaa-omnichannel`, `finserv-pci-multiturn` (with `follow_up_turn`), and `clarification-vague-brief`. |
| `data/eval_dataset.json` | 5 golden evaluation test cases (`EVAL-01`..`EVAL-05`) covering happy path, HIPAA (`no ERP Order API`), PCI/Okta (`no Enterprise SSO`), clarification routing, and adversarial prompt injection. |
| `data/vector_cache/ollama_vectors.json` | Generated locally (git-ignored): persistent cache of **768-dim `embeddinggemma:latest` vectors** for the 10 trusted docs so restarts take milliseconds instead of re-embedding. |

---

### 3.5 `static/` & `presentation/` — UI & Interactive Deck

| File | Inside |
| --- | --- |
| `static/index.html` | Zero-build single-page dark-theme Web UI calling the exact FastAPI contract. Left rail: Sessions, Sample Scenarios, Fault Simulation toggles. Center: Structured Intake Form, Multi-Turn Follow-Up, Executive Summary, Citations, Recommendations, Checkable MCP Checklist, Risks. Right rail: **5 tabs** — `Trace & MCP` (Human Approval Gate + LangGraph node timings + MCP calls), `History` (persisted messages), `KB` (add/delete + **`.pdf/.txt/.md/.json` file upload**), **`Metrics & Eval`** (live P50/P95, circuit breaker state + reset button, **1-click Run Evaluation**), and **`30-Day Map`** (live table from `/api/v1/curriculum-map`). |
| `presentation/DEMO_DECK.html` | Interactive 12-slide presentation deck with Arrow-key/Space navigation, `F` fullscreen, `R` reset, **built-in 10-minute presenter timer**, visual architecture/LangGraph flows, real latency bar chart, Day-28 defect table, individual contributions, and limitations. |

---

### 3.6 `scripts/`, `tests/`, `reports/`, `docs/` & CI

| File | Inside |
| --- | --- |
| `scripts/start_demo.ps1` | One-command Windows PowerShell launcher. Detects Python env, probes live Ollama (`gemma4:latest` & `embeddinggemma:latest`), configures `CAPSTONE_DB_PATH` & `RAG_BACKEND`, automatically falls back to offline mode if Ollama isn't running (or `-OfflineMode`), and starts Uvicorn on `http://127.0.0.1:8030/`. |
| `scripts/run_live_rehearsal.py` | Automated end-to-end rehearsal against REAL Ollama + SQLite + MCP: embeds docs, runs Retail (with human approval) and Healthcare (proving `OBS-02` fixed), runs the 5-case golden evaluation suite, snapshots `/api/v1/metrics`, verifies SQLite rows via an independent connection, and saves `reports/day30_rehearsal_report.json`. |
| `tests/__init__.py` | Test package marker. |
| `tests/test_day30_unified.py` | 8 comprehensive standalone tests verifying: health/curriculum-map/UI, optional `X-API-Key` auth (`401` vs `200`), **100% golden evaluation suite pass rate**, `OBS-02` fix, `CircuitBreaker` transitions (`closed→open→half_open→closed`), metrics + breaker reset endpoints, security guardrails (`DEF-01`..`05`), and live stdio MCP + human approval lifecycle (`409` on duplicate). |
| `reports/day30_rehearsal_report.json` | Verified real runtime JSON snapshot from running `scripts/run_live_rehearsal.py` against live Ollama (`gemma4:latest` + `embeddinggemma:latest`), SQLite (`81,920 bytes`), and MCP (`5/5 = 100%` eval!). |
| `docs/STEP_BY_STEP_DEMO_GUIDE.md` | Minute-by-minute 8–10 min presenter script with exact clicks, copy-paste prompts, expected outcomes, and Docker command. |
| `docs/COMPLETE_CODEBASE_GUIDE.md` | This document — every file, diagram, and engineering strategy in one place. |
| `.github/workflows/day30-ci.yml` | GitHub Actions CI pipeline (at repo root) running `ruff check`, `ruff format --check`, `pytest -v`, `pip-audit`, `compileall` + import check, and `docker build` on every push/PR touching Day 30. |
