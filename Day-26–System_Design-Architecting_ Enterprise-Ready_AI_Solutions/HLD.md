# High-Level Design (HLD)

## 1. Purpose and requirement analysis

### Problem statement

Implementation teams need to translate customer contact-center requirements
into a consistent first-pass solution design. Important facts may be spread
across customer notes, approved implementation guidance, and product
documentation. The assistant should organize the request, find relevant
approved references, show its assumptions, and prepare a proposal for a person
to review.

### Primary users

- **Implementation engineer:** submits a business brief and reviews the
  generated design.
- **Solution architect:** validates feasibility, dependencies, and integration
  assumptions.
- **Approver:** accepts, rejects, or returns a proposal for revision.
- **Knowledge owner:** curates and versions the approved reference corpus.
- **Platform operator:** manages deployments, access policies, service health,
  and audit records.

### Functional requirements

1. Accept a bounded implementation brief with goals, channels, constraints,
   existing systems, and optional requirements.
2. Validate and normalize the brief before processing.
3. Retrieve relevant, approved knowledge with source identifiers and version.
4. Produce a structured recommendation with components, assumptions, open
   questions, risks, and validation steps.
5. Preserve the draft so it can be inspected later.
6. Require a human decision before any future change request can be sent to a
   CXone integration.
7. Record proposal and review events for traceability.
8. Explain uncertainty and return a safe fallback when grounding is weak.

### Non-functional requirements (target design, not measured POC guarantees)

- Tenant isolation and least privilege at every data and tool boundary.
- No direct autonomous production changes.
- Traceability from recommendation claims to retrieved source versions.
- Bounded request size, concurrency, retries, and model/tool timeouts.
- Availability and latency targets agreed with the service owner before launch.
- Cost visibility by tenant, workflow, model, and retrieval operation.
- Data retention, regional processing, and deletion aligned to customer policy.
- Accessibility and clear human override in the user experience.

### Out of scope

- The POC does not authenticate users, store durable records, call an LLM,
  expose MCP, or connect to a real CXone tenant.
- It does not decide licensing, guarantee product support, or execute
  production changes.
- It does not ingest customer data or claim to be authoritative product
  documentation.

## 2. Context and HLD architecture

```mermaid
flowchart LR
    E[Implementation engineer] --> UI[Web UI]
    UI --> GW[API gateway / WAF]
    GW --> ID[Enterprise identity: OIDC / SSO]
    GW --> API[Assistant API]
    API --> ORCH[Workflow orchestrator]
    ORCH --> POLICY[Policy and tenant authorization]
    ORCH --> INTAKE[Requirements analyst stage]
    ORCH --> ARCH[Solution architect stage]
    ORCH --> RISK[Security and reliability review stage]
    ORCH --> RETRIEVE[Retrieval service]
    RETRIEVE --> IDX[(Tenant-filtered vector index)]
    RETRIEVE --> DOCS[(Approved versioned knowledge)]
    INTAKE --> MODEL[Model gateway]
    ARCH --> MODEL
    RISK --> MODEL
    MODEL --> LLM[Approved LLM provider or private model]
    ARCH --> VALIDATE[Output and grounding validator]
    RISK --> VALIDATE
    VALIDATE --> STORE[(Proposal and audit store)]
    STORE --> UI
    APPROVER[Human approver] --> UI
    UI --> DECISION[Approval service]
    DECISION --> CHANGE[Change-request queue]
    CHANGE --> MCP[MCP host / tool policy gateway]
    MCP --> ADAPTER[Allowlisted CXone adapter]
    ADAPTER --> CXONE[Customer CXone tenant]
    API --> OBS[Logs, metrics, traces, alerts]
    ORCH --> OBS
    ADAPTER --> OBS
```

The production workflow can be implemented as explicit LangGraph state and
nodes: requirement analyst, knowledge retrieval, solution architect, security
review, output validation, and human approval. Agent names describe bounded
responsibilities; they do not imply unrestricted autonomous authority.

The model and retrieval components are separated behind interfaces so the
organization can apply provider, region, safety, and cost policies centrally.
An MCP host can expose only reviewed, allowlisted tool schemas to the workflow.
The CXone adapter remains a separately permissioned boundary and should be
implemented only against supported APIs and an approved change process. MCP is
an integration protocol, not an authorization system; the host and adapter
must enforce identity, tenant scope, and policy independently.

### Trust boundaries

1. User/browser to API gateway: identity, request validation, abuse controls.
2. API to tenant-aware workflow: tenant context and authorization.
3. Workflow to retrieved content: retrieved documents are untrusted data, never
   instructions.
4. Workflow to model provider: minimize and classify data before egress.
5. Approval service to CXone adapter: approval is scoped, attributable, and
   checked again at execution time.
6. Adapter to CXone: customer-specific credentials and allowlisted actions.

## 3. Logical data flow

1. Authenticate the user and resolve tenant and role.
2. Validate the request shape, size, and data classification.
3. Create a trace and proposal record; do not log raw sensitive brief content
   by default.
4. The requirement analyst extracts goals, constraints, unknowns, and data
   classifications.
5. Retrieve only documents allowed for this tenant and user.
6. Rank and filter results; preserve source IDs, versions, and access labels.
7. The solution architect composes a structured design; the security/reliability
   reviewer checks trust boundaries, failure behavior, and approvals.
8. Validate schema, citations, policy constraints, and unsupported claims.
9. Return and persist a draft with assumptions and unresolved questions.
10. A human reviewer approves, rejects, or requests changes.
11. If implementation actions are ever supported, convert approval into a
    scoped change request; reauthorize and validate at execution time.
12. Record sanitized audit events and operational metrics.

## 4. Deployment view

### Learning POC

One local FastAPI process, static illustrative knowledge, an in-memory proposal
store, deterministic retrieval, and no outbound integrations.

### Production-minded target

- Stateless API/orchestrator instances behind an authenticated gateway.
- Durable relational store for proposals, decisions, and audit references.
- Managed search/vector service with tenant filters and source versioning.
- Model gateway with provider routing, token budgets, and regional policy.
- Queue for long-running work and a separate approval/change-request service.
- Secret manager, private networking, encryption, key rotation, backups, and
  tested recovery procedures.
- Central logs, metrics, traces, dashboards, alerting, and cost attribution.

Horizontal scale requires external durable storage and idempotent workflow
operations; the in-memory POC cannot be scaled across replicas reliably.

## 5. Success measures

Establish baselines with implementation teams before setting release targets:

- Percentage of recommendations accepted with minor edits.
- Citation coverage and source correctness.
- Unsupported-claim rate on a reviewed evaluation set.
- Time from requirement intake to approved design.
- P50/P95 end-to-end latency and model/tool timeout rate.
- Cost per completed design and per accepted design.
- Security/privacy incidents, unauthorized decisions, and audit completeness.
- Human override and rejection reasons.
