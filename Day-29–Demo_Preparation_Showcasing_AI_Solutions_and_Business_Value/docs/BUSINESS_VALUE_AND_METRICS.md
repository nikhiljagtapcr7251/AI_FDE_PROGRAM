# Business Value & Live Performance Metrics

Source of measured runtime metrics: [reports/live_rehearsal_report.json](../reports/live_rehearsal_report.json)  
Executed: `2026-12-29` against **real local Ollama (`gemma4:latest` + `embeddinggemma:latest`)**, **real persistent SQLite DB (`data/demo_live.db`)**, and **real stdio MCP server**.

## 1. Real Measured Live Performance

| Metric | Measured Value | Notes |
| --- | --- | --- |
| App init + 10-doc dense embedding (`embeddinggemma:latest`) | **`6,454.2 ms`** | 768-dim vectors cached in `data/vector_cache/ollama_vectors.json`; 1 untrusted fixture excluded |
| `retail-voice-crm` (Turn 1, cold LLM load) | **`49,647.39 ms`** | Includes cold load of 6.6 GB `gemma4:latest` (`solution_drafter`: `45,095.6 ms`) |
| `healthcare-hipaa-omnichannel` (warm LLM) | **`20,392.18 ms`** | `solution_drafter`: `13,668.26 ms` |
| `finserv-pci-multiturn` Turn 1 (warm LLM) | **`17,825.59 ms`** | `solution_drafter`: `12,334.96 ms` |
| `finserv-pci-multiturn` Turn 2 (warm LLM) | **`21,137.52 ms`** | Merged `voice`, `email`, `chat` + 4 systems (zero duplicate `Enterprise SSO`) |
| `clarification-vague-brief` | **`120.27 ms`** | Conditional routing skipped RAG, MCP, and LLM |
| Prompt-injection guardrail block | **`270.9 ms`** | Blocked immediately via `guardrail_check → safe_fallback` |
| MCP outage fallback simulation | **`12,681.43 ms`** | Gracefully degraded (`fallback_used=True`, 3 safe checklist items) |
| Persistent SQLite DB (`demo_live.db`) | **`155,648 bytes`** | `6` sessions, `14` messages, `7` proposals, `8` audit logs |

### Per-Node Average Latency (`LangGraph`)

| Node | Calls | Avg (ms) | P95 (ms) | Bottleneck / Optimization Opportunity |
| --- | --- | --- | --- | --- |
| `guardrail_check` | 4 | `0.30` | `0.46` | Negligible |
| `requirement_analyst` | 4 | `1.04` | `1.56` | Negligible |
| `clarification_node` | 1 | `0.53` | `0.53` | Negligible |
| `quality_validator` | 3 | `0.09` | `0.23` | Negligible |
| `knowledge_retriever` (`embeddinggemma`) | 3 | `672.83` | `773.51` | Single query embed over local Ollama |
| `mcp_tool_executor` (3 stdio calls) | 3 | `4,789.36` | `5,845.35` | Spawns 3 short-lived subprocesses → optimize with persistent Streamable HTTP session |
| `solution_drafter` (`gemma4:latest`) | 3 | `23,699.61` | `45,095.60` | Cold load dominates (`45.1s` vs `12.3–13.7s` warm) → keep model warm or use faster cloud endpoint |

### Dense Semantic Retrieval Quality (`embeddinggemma:latest`, 768-dim)

- `finserv-pci-multiturn`: `cxone-security-privacy-v1` scored **`0.7056`** (#1 rank)
- `healthcare-hipaa-omnichannel`: `cxone-security-privacy-v1` scored **`0.6934`** (#1 rank), `cxone-ai-bot-containment-v1` scored **`0.6607`** (#2 rank)
- `retail-voice-crm`: `cxone-omnichannel-routing-v1` scored **`0.5896`** (#1 rank), `cxone-crm-integration-v1` scored **`0.5518`** (#2 rank)
- Untrusted fixture (`untrusted-external-snippet-v0`): **excluded before embedding & retrieval** in every run.

### Transparent Engineering Observation Caught Live

- During `healthcare-hipaa-omnichannel`, `OBS-02` from Day 28 surfaced in real data: `"erp"` matched as a substring inside `"Enterprise SSO"`, causing `Systems=4` instead of `3`. Documented openly as a real word-boundary regex improvement item rather than hidden.

## 2. Business Value Summary (Illustrative Planning Assumptions)

> These are explicit **illustrative assumptions** for business-case storytelling, not audited customer SLA guarantees.

| Dimension | Manual Baseline (Assumed) | With CXone Assistant | Illustrative Impact |
| --- | --- | --- | --- |
| First-draft scoping & discovery synthesis | `2–3 hours` | `~18–21 seconds` (warm local Ollama) | Consistent starting point; frees architects for validation |
| Compliance & checklist assembly (PCI/HIPAA/GDPR) | `1–2 hours` | Automated via MCP tool | Reduces missed mandatory controls |
| Review & governance audit trail | Ad-hoc email/docs | Built-in SQLite proposals + audit logs | Attributable approve/reject trail |
| Per-draft LLM API cost (local Ollama) | N/A | **`$0.00 / token`** | Zero egress & zero API cost for demos/discovery |
| Total first-draft turnaround | **`4–6 hours`** | **`< 1 minute`** (plus human review) | Shifts effort from drafting to higher-value review |
| Quality & safety assurance | Manual spot check | `54/54` automated checks + CI | Repeatable regression & security coverage |
