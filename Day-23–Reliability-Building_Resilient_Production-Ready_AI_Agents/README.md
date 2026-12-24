# Day 23: Agent Reliability POC

A small Next.js demo inspired by LangChat's model-fallback and tool-retry
scenarios. It deterministically simulates temporary model/tool failures and
shows the recovery timeline, retry budget, fallback, and graceful failure.

The simulation makes no LLM or external service calls, needs no API keys, and
does not incur provider charges. It demonstrates the reliability patterns;
it is not a production agent or a benchmark of any model provider.
The model fallback scenario uses LangChain Core's `Runnable.withFallbacks`;
the retry scenario uses a small explicit retry helper so the retryable-error
filter and exponential delay are visible.

## Scenarios

- **Model fallback:** the primary provider returns a simulated transient
  `503`, then the fallback completes the request.
- **Tool retry:** the tool fails twice with a transient error, then succeeds
  within a three-attempt budget.
- **Retry exhaustion:** the tool continues to fail, and the request degrades
  gracefully after the retry budget is exhausted.

Retry timing is shortened for the demo. Production backoff settings should be
chosen based on the provider's retry guidance and service-level objectives.

## Run on Windows

The repository includes a `pnpm-lock.yaml` lockfile. With pnpm installed, run:

```powershell
Set-Location 'Day-23–Reliability-Building_Resilient_Production-Ready_AI_Agents'
pnpm install --frozen-lockfile
pnpm dev
```

If pnpm is not installed, invoke the lockfile's pinned version with npm:

```powershell
npm exec --yes --package=pnpm@10.25.0 -- pnpm install --frozen-lockfile
npm exec --yes --package=pnpm@10.25.0 -- pnpm dev --hostname 127.0.0.1
```

Open [http://localhost:3000](http://localhost:3000), choose a scenario, and
click **Run scenario**.

## Validate

```powershell
pnpm test
pnpm lint
pnpm build
```

## Reference

Pattern inspiration: [christian-bromann/langchat](https://github.com/christian-bromann/langchat),
which demonstrates LangChain agent patterns including model fallback and tool
retry. This POC is a separate, key-free simulation rather than a copy of that
application.
