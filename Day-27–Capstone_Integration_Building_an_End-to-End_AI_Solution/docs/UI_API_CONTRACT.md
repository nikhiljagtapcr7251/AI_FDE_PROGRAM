# UI / API Contract Specification

Base URL (local default): `http://127.0.0.1:8027`  
Interactive Swagger UI: `/docs` | ReDoc: `/redoc` | Machine-readable contract summary: `GET /api/v1/contract/summary`

Every HTTP response includes an `X-Trace-ID` header for end-to-end correlation.

## 1. Endpoint Catalog

| Method | Path | Purpose | Success Status |
| --- | --- | --- | --- |
| `GET` | `/` | Serves the built-in single-page Web UI | `200` |
| `GET` | `/api/v1/health` | Service liveness, RAG backend, LLM mode, counts | `200` |
| `GET` | `/api/v1/contract/summary` | OpenAPI endpoint and schema inventory | `200` |
| `GET` | `/api/v1/workflow/diagram` | Mermaid source for the compiled LangGraph graph | `200` |
| `GET` | `/api/v1/scenarios` | Pre-built CXone demo scenarios | `200` |
| `GET` | `/api/v1/audit-logs` | Recent sanitized audit events | `200` |
| `POST` | `/api/v1/requirements/intake` | Step 1: Parse & normalize requirements | `200` |
| `GET` | `/api/v1/documents` | Step 2: List knowledge base documents | `200` |
| `POST` | `/api/v1/documents` | Step 2: Add JSON document to RAG index | `201` |
| `POST` | `/api/v1/documents/upload` | Step 2: Upload `.pdf`, `.txt`, `.md`, `.json` | `201` |
| `DELETE` | `/api/v1/documents/{source_id}` | Step 2: Remove document from RAG index | `200` |
| `POST` | `/api/v1/documents/search` | Step 2: Trust-aware RAG similarity search | `200` |
| `GET` | `/api/v1/mcp/tools` | Step 4: Discover live MCP server tools | `200` |
| `POST` | `/api/v1/mcp/tools/call` | Step 4: Policy-checked MCP tool invocation | `200` |
| `POST` | `/api/v1/solutions/generate` | Steps 3 & 5: Run full workflow from structured intake | `201` |
| `POST` | `/api/v1/assistant/chat` | Steps 3, 5 & 7: Multi-turn follow-up / unified chat | `200` |
| `GET` | `/api/v1/solutions` | List generated proposals (optional `?session_id=`) | `200` |
| `GET` | `/api/v1/solutions/{proposal_id}` | Retrieve a single proposal by UUID | `200` |
| `POST` | `/api/v1/solutions/{proposal_id}/decision` | Record human approve/reject decision | `200` |
| `POST` | `/api/v1/sessions` | Step 7: Create a new conversation session | `201` |
| `GET` | `/api/v1/sessions` | Step 7: List sessions | `200` |
| `GET` | `/api/v1/sessions/{session_id}` | Step 7: Full session history & merged context | `200` |
| `DELETE` | `/api/v1/sessions/{session_id}` | Step 7: Delete session and cascade messages/proposals | `200` |

## 2. Core Request Schemas

### `RequirementIntakeRequest` (`extra="forbid"`)

```json
{
  "session_id": "optional-existing-session-id",
  "business_context": "Retail support center modernizing voice routing with Salesforce screen-pop.",
  "goals": ["Reduce warm transfers by 25%"],
  "channels": ["voice", "sms"],
  "systems": ["Salesforce Service Cloud"],
  "constraints": ["Zero downtime cutover"],
  "requirements": ["Callback-in-queue during peak hours"],
  "compliance": ["SOC 2"],
  "priority": "high"
}
```

### `AssistantChatRequest` (`extra="forbid"`)

```json
{
  "session_id": "sess-abc123def456",
  "message": "Also add web chat support with virtual agent containment and ServiceNow escalation.",
  "role": "engineer"
}
```

### `DecisionRequest` (`extra="forbid"`)

```json
{
  "decision": "approved",
  "reviewer": "architect@example.test",
  "comment": "Reviewed citations and compliance controls; ready for sandbox scoping."
}
```

## 3. Core Response Schemas

### `SolutionDraft`

Key fields consumed by the UI and external integrators:

- `proposal_id` (UUID), `session_id`, `trace_id`, `turn_number`
- `status`: `draft | needs_clarification | degraded | blocked | approved | rejected`
- `summary`, `llm_mode`, `fallback_used`
- `structured_requirements`: normalized `StructuredRequirement`
- `recommendations[]`: `{ area, title, recommendation, rationale, priority, source_ids[] }`
- `architecture_components[]`: `{ name, layer, responsibility, security_boundary, source_ids[] }`
- `phased_plan[]`: `{ phase, objective, deliverables[], exit_criteria }`
- `checklist[]`: `{ id, phase, task, owner, required, source }`
- `sources[]`: `{ source_id, title, category, version, score, excerpt }`
- `mcp_tool_calls[]`: `{ tool_name, status, duration_ms, fallback_used, output, error }`
- `assumptions[]`, `open_questions[]`, `risks[]`
- `validation_findings[]`: `{ severity, code, message }`
- `workflow_trace[]`: `{ node, status, duration_ms, summary }`
- `human_approval_required`: always `true`
- `decision`: `null` or `{ decision, reviewer, comment, decided_at }`

### Uniform `ErrorResponse`

Returned for `400`, `404`, `409`, `413`, `422`, `500`, and `503`:

```json
{
  "error_code": "VALIDATION_ERROR",
  "message": "Request payload failed schema validation.",
  "trace_id": "tr-1a2b3c4d5e6f",
  "recoverable": true,
  "fallback_used": false,
  "details": {}
}
```

## 4. Optional Demo Fault Header

When `ENABLE_FAULT_INJECTION=true` (default for local dev/demo; set `false` in production):

- `X-Demo-Fault: retrieval` — simulates RAG outage and returns a degraded draft with `fallback_used=true`.
- `X-Demo-Fault: mcp` — simulates MCP server outage and returns fallback checklist/boundary notes.
- `X-Demo-Fault: retrieval,mcp` — simulates both failing simultaneously.
