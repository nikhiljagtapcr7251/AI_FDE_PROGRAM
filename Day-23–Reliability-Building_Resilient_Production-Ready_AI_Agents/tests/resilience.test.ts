import assert from "node:assert/strict";
import test from "node:test";
import {
  RetryExhaustedError,
  TransientServiceError,
  runModelFallback,
  withRetry,
} from "../lib/resilience";

test("LangChain fallback runnable handles a transient primary failure", async () => {
  const events: Parameters<typeof runModelFallback>[0] = [];
  const result = await runModelFallback(events);

  assert.equal(result, "The request completed using the fallback model.");
  assert.equal(events[0].title, "Primary model");
  assert.equal(events[1].status, "fallback");
  assert.equal(events[2].title, "Fallback model");
});

test("retry succeeds within its attempt budget using exponential delays", async () => {
  const delays: number[] = [];
  let calls = 0;
  const result = await withRetry(
    async () => {
      calls += 1;
      if (calls < 3) {
        throw new TransientServiceError("temporary outage");
      }
      return "recovered";
    },
    {
      maxAttempts: 3,
      initialDelayMs: 10,
      isRetryable: (error) => error instanceof TransientServiceError,
      wait: async (delay) => {
        delays.push(delay);
      },
    },
  );

  assert.equal(result, "recovered");
  assert.equal(calls, 3);
  assert.deepEqual(delays, [10, 20]);
});

test("retry stops at the configured maximum", async () => {
  let calls = 0;
  await assert.rejects(
    withRetry(
      async () => {
        calls += 1;
        throw new TransientServiceError("temporary outage");
      },
      {
        maxAttempts: 2,
        initialDelayMs: 0,
        isRetryable: (error) => error instanceof TransientServiceError,
        wait: async () => {},
      },
    ),
    (error: unknown) =>
      error instanceof RetryExhaustedError && error.attempts === 2,
  );
  assert.equal(calls, 2);
});
