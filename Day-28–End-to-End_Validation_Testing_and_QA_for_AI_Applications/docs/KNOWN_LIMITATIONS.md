# Known Limitations & Improvement Recommendations

While all 6 defects found during Day 28 validation are resolved and verified, the following constraints remain intentional boundaries of this learning capstone and must be addressed before production deployment.

| Area | Current Limitation | Risk / Impact | Recommended Next Step |
| --- | --- | --- | --- |
| **Authentication & RBAC** | No OIDC/SSO login; reviewer identity (`reviewer` field) and MCP `role` are caller-supplied strings. | Medium–High (in untrusted networks) | Integrate enterprise OIDC/JWT middleware, derive tenant/user/role server-side, and enforce RBAC per route. |
| **Prompt-Injection Defense** | Regex-based detection catches common direct/paraphrased attacks but cannot catch subtle semantic or multi-lingual jailbreaks or base64 obfuscation. | Medium | Layer an ML classifier / LLM guardrail model plus strict output-policy verification and sandboxing. |
| **Retrieval Engine (Default)** | Default `RAG_BACKEND=local` uses lexical TF-IDF cosine similarity (deterministic & offline), which misses pure synonym matches when wording diverges. | Low–Medium | Enable `RAG_BACKEND=chroma` (or managed Qdrant/pgvector) with hybrid dense + BM25 reranking and RAGAS regression thresholds. |
| **LLM Synthesis (Default)** | Default `LLM_PROVIDER=local` uses grounded deterministic templates rather than live generative reasoning. | Low (for demos) | Benchmark optional `ollama`/`groq`/`openai` modes with structured output verification and token cost budgets. |
| **Persistence & Scaling** | SQLite (`data/capstone.db`) and LangGraph `MemorySaver` are single-process stores; restarting loses in-memory LangGraph checkpoints (though SQLite keeps session messages/proposals). | Medium | Migrate to PostgreSQL + `PostgresSaver` checkpointer for horizontal replicas and HA. |
| **MCP Process Overhead** | Each MCP tool call spawns a short-lived stdio subprocess (~1–2s per call on Windows). | Low–Medium (latency) | Keep a pooled/persistent MCP client session or migrate to Streamable HTTP transport for production throughput. |
| **Knowledge Base Scope** | Corpus (`data/knowledge_base.json`) is illustrative demo content, not authoritative vendor documentation. | Medium | Connect to approved, versioned customer/NICE CXone documentation with ACL labels and expiration metadata. |
| **CXone Tenant Execution** | Human approval updates proposal state only; no live CXone API provisioning adapter exists. | Low (intentional safety control) | If ever required, build a separately authorized, idempotent, signed change-request adapter behind CAB approval. |
| **Rate Limiting & Abuse** | No per-user/per-IP rate limiting or request throttling middleware. | Medium | Add API gateway/WAF rate limiting, token quotas, and concurrency caps. |
| **Accessibility & UI Polish** | Built-in `static/index.html` is functional for demos but lacks full keyboard navigation, ARIA annotations, and automated Playwright/Cypress E2E browser tests. | Low | Add automated UI E2E tests and a full WCAG 2.1 AA audit if deploying to end users. |
| **Dependency & Container Checks** | `pip-audit` and `docker build` run in GitHub Actions CI rather than inside the offline sandbox. | Low | Monitor GitHub Actions workflow runs and enable branch protection required checks. |

## Unresolved Low-Priority Observations

- **OBS-01 (Informational):** In `scripts/run_defect_probe.py`, `CHECK_fault_header_ignored_in_prod` ran with `mcp_enabled=False`, so the proposal reported `status="degraded"` solely due to MCP being disabled (while RAG still succeeded with 4 cited sources, proving `X-Demo-Fault: retrieval` was ignored).
- **OBS-02 (Informational):** `app/synthesizer.py` uses substring matching for system keyword extraction, which can trigger false positives on short terms (e.g., `"sap"` inside unrelated words). Moving to word-boundary regexes is recommended as a minor polish item.
