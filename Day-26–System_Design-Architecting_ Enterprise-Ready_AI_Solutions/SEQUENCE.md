# End-to-end sequence

## Design request and human approval

The diagram includes production target components. The runnable POC only
simulates the API, local retrieval, templated draft, in-memory proposal, and
decision record; model, identity provider, durable stores, and CXone adapter
are not connected.

```mermaid
sequenceDiagram
    actor Engineer
    participant UI as Assistant UI
    participant IdP as Enterprise IdP
    participant API as Assistant API
    participant WF as Workflow
    participant KB as Tenant-filtered knowledge
    participant Agents as Analyst / Architect / Reviewer
    participant LLM as Model gateway
    participant DB as Proposal/audit store
    actor Reviewer
    participant Adapter as CXone adapter (future)
    participant CX as CXone tenant

    Engineer->>UI: Enter requirements
    UI->>IdP: Authenticate (production)
    IdP-->>UI: Identity and role (production)
    UI->>API: POST /design + access token
    API->>API: Validate schema, size, tenant, policy
    API->>WF: Start trace and design workflow
    WF->>Agents: Extract goals, constraints, unknowns
    WF->>KB: Search approved content with ACL filter
    KB-->>WF: Ranked passages + source IDs/versions
    WF->>Agents: Provide normalized brief and cited evidence
    Agents->>LLM: Minimized brief + untrusted context (production)
    LLM-->>Agents: Structured draft (production)
    Agents-->>WF: Draft, risks, and open questions
    WF->>WF: Validate schema, source support, policy
    WF->>DB: Save draft and audit metadata
    API-->>UI: 201 draft + sources + open questions
    UI-->>Engineer: Display draft; no changes made
    Engineer->>Reviewer: Request review
    Reviewer->>UI: Approve or reject with rationale
    UI->>API: POST /design/{id}/decision
    API->>API: Re-authorize reviewer and check draft state
    API->>DB: Record decision
    API-->>UI: Decision recorded
    Note over API,Adapter: Approval alone never executes a CXone change
    opt Separately approved implementation request
        API->>Adapter: Scoped, signed, idempotent change request
        Adapter->>Adapter: Re-check identity, approval, policy, plan hash
        Adapter->>CX: Call supported tenant API
        CX-->>Adapter: Result
        Adapter->>DB: Audit result and correlation ID
    end
```

## POC request walk-through

1. `POST /design` validates a local request.
2. The lexical retriever matches it against the tiny illustrative
   `data/knowledge_base.json`.
3. The template composer emits a draft and source IDs.
4. The proposal is stored in memory and returned with `201`.
5. `GET /design/{id}` reads that draft from the same process.
6. `POST /design/{id}/decision` records approve/reject in memory.
7. No outbound network request or CXone change occurs at any point.
