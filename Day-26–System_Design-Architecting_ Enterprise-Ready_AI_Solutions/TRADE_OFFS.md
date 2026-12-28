# Architecture trade-offs

| Decision | Chosen for this design | Alternative | Benefit | Cost/risk and revisit trigger |
| --- | --- | --- | --- | --- |
| Human-reviewed draft before action | Required | Autonomous execution | Limits impact and lets experts catch incorrect assumptions | More review time; revisit only after narrow actions have strong evaluation, approval policy, and rollback |
| Modular monolith for initial service | One API/orchestrator with clear interfaces | Many microservices | Easier to teach, deploy, and debug | Shared scaling/failure domain; split only when ownership or scaling demands it |
| RAG over approved knowledge | Retrieve cited sources at design time | Fine-tune product knowledge into model | Knowledge can be versioned and updated without model retraining | Retrieval quality and source curation are operational work |
| Lexical retrieval in POC | Transparent deterministic matching | Embeddings/vector search or hybrid search | No model, index service, or credential required; easy to inspect | Lower recall and no semantic understanding; production must benchmark hybrid options |
| In-memory POC state | Process-local dictionary | Relational durable store | Minimal setup for an architecture demonstration | Lost on restart; not horizontally safe; replace before team use |
| Synchronous short workflow | Return a draft in one request | Queue and asynchronous job | Simple API and user flow | Long model calls tie up request path; move to jobs when measured latency/reliability needs require |
| Provider gateway abstraction | Central policy boundary | Direct calls from every component | Centralized region, model, budgets, redaction, and failover | Additional component and operational ownership |
| Separate change adapter | Narrow, allowlisted integration with authorization | General-purpose model tool access | Reduces authority and narrows blast radius | More integration design and approval workflow |
| Strong citations and open questions | Include source IDs and explicit unknowns | Fluent but uncited single answer | Easier human verification and correction | Output is longer and less polished; useful for high-impact implementation decisions |
| Bounded retries and timeouts | Retry transient idempotent work only | Retry all failures or wait indefinitely | Predictable latency/cost and fewer duplicate effects | Some transient failures surface to users; improve through measured policies |
| Tenant-scoped caches | Cache retrieval only with tenant/corpus key | Shared global cache | Avoids cross-tenant information leakage | Lower cache hit rate and more cache metadata |
| Conservative model fallback | Return partial cited draft/unavailable state | Always switch to a different model | Avoids silently changing privacy, region, or quality characteristics | Lower availability during outage; fallback must be explicitly approved |

## Decision principles

1. Prefer the least authority necessary to answer the user.
2. Keep recommendation generation separate from configuration changes.
3. Make source provenance and uncertainty visible.
4. Optimize for measured cost per accepted design, not token price alone.
5. Start with the simplest deployable topology that meets explicit SLOs.
6. Revisit decisions using workload data, threat reviews, and user feedback.
