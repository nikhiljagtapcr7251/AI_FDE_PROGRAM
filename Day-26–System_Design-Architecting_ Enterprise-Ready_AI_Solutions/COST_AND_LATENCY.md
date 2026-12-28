# Cost and latency assumptions

This is an illustrative planning model, not a vendor quote or a benchmark.
Prices, model names, CXone entitlements, region, service limits, and hosting
rates change. Replace every assumption with current procurement data and
measured workload results before an investment decision.

## Workload assumptions for an example estimate

Example usage: 1,000 completed design sessions per month.

| Variable | Example assumption | Why it matters |
| --- | ---: | --- |
| Input tokens per session | 8,000 | Requirements plus retrieved context and instructions |
| Output tokens per session | 2,000 | Structured recommendation and explanation |
| Retrieval calls per session | 2 | Initial lookup and optional focused follow-up |
| Cacheable repeat queries | 20% | Potential to reuse safe, versioned retrieval results |
| Retries | 5% of sessions | Expected transient provider or network failures |

These are placeholders for a calculator. Actual token counts depend heavily on
document chunking, prompt shape, user edits, and selected model.

## Monthly variable model cost

Let:

- `N` = sessions per month
- `Ti` = mean input tokens/session
- `To` = mean output tokens/session
- `Pi` = provider input price per million tokens
- `Po` = provider output price per million tokens

Then:

```text
LLM cost/month = N × ((Ti × Pi) + (To × Po)) / 1,000,000
```

If price is quoted per million tokens, with `N=1,000`, `Ti=8,000`, and
`To=2,000`:

```text
LLM cost/month = 8 × Pi + 2 × Po
```

This does not include embedding jobs, search/vector storage, API hosting,
observability, backups, networking, support, or separately billed CXone
services. Add these as separate line items using current vendor quotes.

## Cost controls

- Use retrieval to provide only relevant, permission-filtered context.
- Cap request, retrieved-context, and completion tokens per tenant.
- Use a smaller approved model for classification/normalization; route complex
  synthesis to a larger model only when evaluation shows benefit.
- Cache deterministic retrieval results by tenant, corpus version, and query
  fingerprint; do not share cache entries across tenant boundaries.
- Avoid caching user-specific generated answers unless privacy and freshness
  controls are explicit.
- Record token counts and cost estimates per trace; alert on budget thresholds.
- Set per-user concurrency, rate, and monthly quotas.
- Measure model quality and accepted-design rate alongside cost; lowest token
  cost is not necessarily lowest cost per useful outcome.

## Latency budget (initial targets to validate)

| Stage | Example budget |
| --- | ---: |
| API ingress, validation, authorization | 50–150 ms |
| Retrieval | 100–400 ms |
| Model call | 1.5–8 s |
| Output validation and persistence | 50–300 ms |
| Total draft response | approximately 2–10 s |

Targets are hypotheses, not observed performance. Measure P50/P95/P99 under
representative tenant data, model region, concurrency, and network conditions.
Human review time is outside this API latency budget.

## Latency optimization and reliability

- Parallelize independent retrieval/query preparation only when it preserves
  access checks and traceability.
- Reduce retrieved context and avoid sending whole documents.
- Stream draft progress in the UI when the model path is long, while clearly
  marking output as incomplete until validated.
- Use bounded timeouts for every external dependency and an overall workflow
  deadline.
- Retry transient, idempotent calls with exponential backoff and jitter; do
  not blindly retry non-idempotent change operations.
- Prefer a cited partial draft or explicit unavailable result over inventing
  an answer after retrieval/provider failure.
- Use queueing and asynchronous jobs for large documents or long-running
  analyses; return a job ID and support polling/cancellation.
- Track stage duration, queue wait, provider latency, token volume, timeout,
  retry, and fallback rates.
