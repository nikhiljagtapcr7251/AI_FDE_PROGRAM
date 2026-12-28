# Day 26: System Design for Enterprise AI

## CXone Implementation Assistant — architecture POC

This project demonstrates how to design an enterprise-minded assistant that
turns a contact-center implementation brief into a reviewable recommendation.
It contains HLD and LLD documents, sequence and architecture diagrams, a threat
model, cost/latency assumptions, trade-offs, and a small runnable API.

It is a standalone Day-26 learning project in the
[AI FDE Program repository](../README.md). The design target is enterprise
architecture; the runnable application is intentionally a small local POC.

> **Scope:** The runnable API is an offline teaching simulation. It uses
> deterministic keyword retrieval and templates. It does not call an LLM, MCP
> server, or CXone tenant/API. The sample knowledge is illustrative, not
> authoritative CXone product documentation. Verify product capabilities,
> licensing, regional availability, and supported APIs with the customer and
> current vendor documentation before using a real design.

## The app in one picture

```mermaid
flowchart LR
    U[Implementation engineer] -->|Implementation brief| API[FastAPI request API]
    API --> V[Validate and normalize]
    V --> R[Retrieve approved sample knowledge]
    R --> P[Deterministic recommendation composer]
    P --> C[Grounding and safety checks]
    C --> D[(Draft proposal)]
    D --> H[Human reviewer]
    H -->|Approve or reject| D
    D -. future, separately authorized adapter .-> X[CXone tenant]
```

In this POC, the dotted CXone connection is **not implemented**. Approval only
changes the proposal's recorded status; it never provisions, changes, or
deletes anything in CXone.

## Documentation map

| Document | What it answers |
| --- | --- |
| [HLD.md](HLD.md) | Users, requirements, context, components, data flow, deployment boundaries |
| [LLD.md](LLD.md) | API contracts, schemas, retrieval, workflow states, component responsibilities |
| [SEQUENCE.md](SEQUENCE.md) | Step-by-step request and human approval sequence |
| [THREAT_MODEL.md](THREAT_MODEL.md) | Assets, trust boundaries, threats, mitigations, residual risks |
| [COST_AND_LATENCY.md](COST_AND_LATENCY.md) | Explicit planning assumptions, example cost model, latency budget, optimizations |
| [TRADE_OFFS.md](TRADE_OFFS.md) | Design alternatives and why the sample chooses a small, auditable path |
| [RUNBOOK.md](RUNBOOK.md) | Local setup, example requests, tests, limitations, and next steps |

## What this project covers

- **Requirement analysis:** Collect a use case, goals, channels, constraints,
  systems, and open questions.
- **HLD:** Show browser/API, identity, orchestration, retrieval, model gateway,
  audit, and the separately controlled CXone adapter boundary.
- **LLD:** Specify endpoints, request/response data, workflow state, agent-like
  responsibilities, error behavior, and adapter contracts.
- **Sequence:** Follow a brief from validation through retrieval, draft,
  validation, and human approval.
- **Threat modeling:** Address prompt injection, tenant isolation, data
  exposure, tool authorization, supply chain, and abuse.
- **Cost and latency:** Show assumptions and formulas rather than claiming
  vendor prices or measured production performance.
- **Trade-offs and reliability:** Explain synchronous draft generation,
  bounded retries, timeouts, fallbacks, observability, and scaling choices.
- **Runnable local demo:** FastAPI `POST /design`, `GET /design/{id}`, and
  `POST /design/{id}/decision`.

The design documents describe a proposed LangGraph-style sequence of bounded
requirements, architecture, and security-review stages, plus an MCP host/tool
policy boundary for future integrations. The runnable prototype uses a
deterministic single-process workflow, not LangGraph, MCP, or an LLM.

## GitHub Actions CI

The [Day-26 CI workflow](../.github/workflows/day26-ci.yml) runs on pull
requests and pushes to `main` when this project or its workflow file changes.
It can also be started manually from the repository's **Actions** tab.

The workflow uses Python 3.12 on Ubuntu and runs these checks:

1. Install the application and development dependencies.
2. Run `ruff check app tests` and `ruff format --check app tests`.
3. Run the pytest API suite.
4. Run `pip-audit` against the application's `requirements.txt`.
5. Compile the application/tests and verify that the FastAPI app imports.

Any failed check fails the workflow job. To prevent merging when a check fails,
configure the workflow's **Lint, test, audit, and validate** job as a required
status check in the GitHub branch ruleset; adding a workflow alone does not
enable branch protection. This workflow has been added to the local source
tree; a hosted GitHub Actions run requires pushing the changes to GitHub. No
hosted run result is claimed by the local validation below.

## Quick start (Windows PowerShell)

From the repository root:

```powershell
Set-Location 'Day-26–System_Design-Architecting_ Enterprise-Ready_AI_Solutions'
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8026 --reload
```

Then open <http://127.0.0.1:8026/docs>. Binding to loopback keeps this
unauthenticated learning POC on your machine.

To run the same quality checks locally from the project directory:

```powershell
ruff check app tests
ruff format --check app tests
pytest -v
pip-audit -r requirements.txt
python -m compileall -q app tests
python -c "from app.main import app; assert app.title"
```

## Suggested learning order

1. Read [HLD.md](HLD.md) to understand the actors and system boundaries.
2. Read [LLD.md](LLD.md) and [SEQUENCE.md](SEQUENCE.md) to trace a single
   proposal through the API.
3. Run the POC and inspect the generated proposal and retrieved source IDs.
4. Submit a decision and observe that it records review only—it does not call
   CXone.
5. Read [THREAT_MODEL.md](THREAT_MODEL.md), then [COST_AND_LATENCY.md](COST_AND_LATENCY.md)
   and [TRADE_OFFS.md](TRADE_OFFS.md).
6. Run `pytest -v` and compare the tests to the requirements and failure paths.
7. Review the CI run for the commit or pull request and configure the required
   status check if this repository uses branch protection.

## Requirements-to-deliverables map

| Requested deliverable | Where to find it |
| --- | --- |
| Requirement analysis | HLD, section 1 |
| High-level design | HLD and architecture diagram |
| Low-level design | LLD, API contracts, workflow, and data models |
| End-to-end sequence diagram | SEQUENCE.md |
| Security threat model | THREAT_MODEL.md |
| Cost and latency assumptions | COST_AND_LATENCY.md |
| Architecture trade-offs | TRADE_OFFS.md |
| Working sample | `app/` and `tests/` |

## Production implementation would still need

Real identity and tenant authorization, approved CXone API specifications and
credentials, durable storage, managed secrets, infrastructure and network
controls, a real model and retrieval stack, evaluation data, operational
dashboards, retention rules, and a change-approval process. See each design
document for additional assumptions and non-goals.
