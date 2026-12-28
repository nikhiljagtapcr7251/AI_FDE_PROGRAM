# Low-Level Design (LLD)

## 1. Service boundaries

| Component | Responsibility | POC implementation |
| --- | --- | --- |
| API router | Request/response contract and HTTP status codes | `app/main.py` |
| Requirement normalizer | Validate bounded input and create normalized fields | Pydantic request model |
| Knowledge retriever | Return top matching approved references | Local lexical scoring |
| Recommendation composer | Turn input and references into a structured draft | Deterministic template |
| Validator | Ensure output shape and required review state | Pydantic response model |
| Proposal store | Retrieve and update proposal state | In-memory dictionary |
| Human decision endpoint | Record approve/reject with reviewer identity field | `POST /design/{id}/decision` |
| CXone adapter | Future, allowlisted integration boundary | Not implemented; no network call |

The production target should split these responsibilities only when there is
an operational need. The sample keeps the components in one process so the
flow is easy to follow.

## 2. API contract

### `GET /health`

Returns `200` and `{"status":"ok"}`. This is a process liveness example, not a
full dependency readiness check.

### `POST /design`

Creates a draft; returns `201 Created`.

Example request:

```json
{
  "business_context": "A retail support center wants to improve call routing.",
  "goals": ["Route billing questions to the billing team", "Reduce transfers"],
  "channels": ["voice"],
  "constraints": ["Keep current CRM"],
  "systems": ["CRM"],
  "requirements": ["Support business-hours routing"]
}
```

Validation:

- `business_context`: required, trimmed, 10–2000 characters.
- `goals`: 1–10 non-empty strings, each at most 200 characters.
- `channels`, `constraints`, `systems`, `requirements`: at most 10 entries;
  each entry is trimmed and bounded.
- Extra fields are rejected by the request schema.
- Production should apply tenant/user authorization before retrieval.

Example response (abridged):

```json
{
  "proposal_id": "uuid",
  "status": "draft",
  "summary": "Draft design for ...",
  "recommendations": [
    {
      "area": "routing",
      "recommendation": "...",
      "reason": "...",
      "source_ids": ["routing-basics-v1"]
    }
  ],
  "assumptions": ["..."],
  "open_questions": ["..."],
  "risks": ["..."],
  "human_approval_required": true
}
```

### `GET /design/{proposal_id}`

Returns the stored proposal or `404`. The POC store is process-local and
ephemeral; restarting the process loses proposals.

### `POST /design/{proposal_id}/decision`

Example request:

```json
{
  "decision": "approved",
  "reviewer": "architect@example.test",
  "comment": "Reviewed assumptions; proceed to a separately scoped change plan."
}
```

`decision` must be `approved` or `rejected`; `reviewer` is required. Returns
`200` with the updated proposal. A decision is recorded only; it performs no
CXone action. A production service must derive reviewer identity from the
authenticated principal, not trust a caller-provided identity string.

### Error behavior

| Status | Meaning |
| --- | --- |
| `201` | Draft created |
| `200` | Proposal fetched or decision recorded |
| `404` | Unknown proposal ID |
| `409` | Proposal is no longer in a reviewable state |
| `422` | Invalid request fields |
| `503` | A production dependency is unavailable and no safe fallback applies |

## 3. Data structures

### Requirement brief

```text
business_context: string
goals: list[string]
channels: list[string]
constraints: list[string]
systems: list[string]
requirements: list[string]
```

### Retrieved source

```text
source_id: string
title: string
content: string
version: string
score: float
```

Production source records additionally need tenant/ACL labels, owner, approval
state, effective dates, classification, source URI, and deletion/version
metadata. Apply authorization filters before ranking results.

### Proposal

```text
proposal_id: UUID
status: draft | approved | rejected
created_at: UTC timestamp
request: normalized brief
recommendations: list[recommendation]
sources: list[source reference]
assumptions: list[string]
open_questions: list[string]
risks: list[string]
human_approval_required: true
decision: optional reviewer, timestamp, decision, comment
```

Production data should include tenant ID, creator subject ID, trace ID,
schema/version, retention deadline, and optimistic concurrency version.
Do not store raw secrets or unnecessary personal data in a proposal.

## 4. Workflow logic

1. Validate request length and required goals.
2. Normalize text for matching.
3. Retrieve a bounded number of approved local documents.
4. Rank by lexical overlap; lexical score is a demo relevance signal, not
   semantic confidence.
5. Compose recommendations only from the sample templates and attach source
   IDs. The sample does not generate free-form LLM answers.
6. Add assumptions/open questions where customer or tenant facts are unknown.
7. Create proposal with status `draft` and `human_approval_required=true`.
8. On decision, require existing status `draft`; transition once to
   `approved` or `rejected`.
9. Return `409` for duplicate decisions. Never call a tenant integration.

### State transition

```mermaid
stateDiagram-v2
    [*] --> draft: POST /design
    draft --> approved: reviewer approves
    draft --> rejected: reviewer rejects
    approved --> [*]
    rejected --> [*]
```

An approved design is not an executed implementation. A future executor must
create a separate, scoped change request and independently reauthorize it.

## 5. Future agent and MCP boundaries

### Proposed workflow agent responsibilities

- **Requirements analyst:** produce a typed brief, success measures, missing
  information, and data-classification flags. Cannot call external tools.
- **Knowledge researcher:** retrieve authorized sources and return excerpts,
  source IDs, versions, and access labels. Cannot broaden ACLs.
- **Solution architect:** propose components, integrations, sequence, and
  trade-offs using the brief and cited sources.
- **Security/reliability reviewer:** flag identity, privacy, failure, cost, and
  operational gaps. Cannot approve its own proposal.
- **Validator:** enforce response schema, citation references, prohibited
  content, and mandatory open questions. Rejects invalid results.
- **Human approver:** makes the decision through an authenticated approval
  service; approval is scoped to the exact proposal version.

The agents are constrained workflow stages, not independent processes with
general-purpose tools. A production LangGraph state can include tenant ID,
trace ID, normalized brief, retrieved source references, draft, validation
findings, and decision state. Store only necessary fields, with access controls
and retention rules.

### MCP security boundary

An MCP host may connect the workflow to reviewed tools such as read-only
capability lookup, implementation checks, or an approval-ticket service. Before
adding any tool:

1. Define a typed, narrow tool input/output schema and clear owner.
2. Authenticate the caller and authorize tenant/resource/action server-side.
3. Keep secrets in a managed secret store, never in model context or tool
   responses.
4. Apply destination allowlists, timeouts, rate limits, output size limits,
   redaction, audit, and idempotency as appropriate.
5. Require human approval for any action that changes tenant configuration.
6. Test malicious arguments, cross-tenant IDs, replay, timeout, and error cases.

The protocol does not by itself make a tool safe or grant permission.

## 6. Future MCP/CXone adapter contract

Conceptual boundary only; this project does not define or call vendor-specific
CXone operations:

```text
propose_change(tenant_id, change_plan, idempotency_key)
  -> change_request_id, status

get_change_status(tenant_id, change_request_id)
  -> status, safe_summary
```

The adapter should:

- Expose a small allowlist of read or change capabilities, not a generic shell
  or unrestricted HTTP tool.
- Require a tenant-scoped service identity and action-specific authorization.
- Verify current approval, reviewer, expiry, plan hash, and idempotency key.
- Validate all fields against a versioned schema and customer policy.
- Use timeouts, bounded retries for safe/idempotent operations, and audit events.
- Return only necessary data and redact secrets/tokens.
- Keep destructive or high-impact actions behind a separate approval path.

## 7. Reliability and observability hooks

Production workflow steps should carry a trace ID and emit duration, status,
retry count, model name/version, prompt/template version, token counts, retrieval
source IDs, and safe error class. Avoid recording raw prompt, customer text,
credentials, or document bodies unless explicitly permitted and protected.

Use explicit connect/read timeouts. Retry only transient errors and only when
the operation is idempotent. Return a cited partial draft or a clear unavailable
response rather than inventing a result when retrieval/model dependencies fail.
