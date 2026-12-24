import { RunnableLambda } from "@langchain/core/runnables";

export type ScenarioEventStatus =
  | "info"
  | "retry"
  | "success"
  | "fallback"
  | "failure";

export type ScenarioEvent = {
  status: ScenarioEventStatus;
  title: string;
  detail: string;
  attempt?: number;
};

export class TransientServiceError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "TransientServiceError";
  }
}

export class RetryExhaustedError extends Error {
  readonly attempts: number;

  constructor(attempts: number) {
    super(`The operation failed after ${attempts} attempts.`);
    this.name = "RetryExhaustedError";
    this.attempts = attempts;
  }
}

type RetryOptions = {
  maxAttempts: number;
  initialDelayMs: number;
  isRetryable: (error: unknown) => boolean;
  wait?: (milliseconds: number) => Promise<void>;
  onRetry?: (attempt: number, delayMs: number, error: Error) => void;
};

const sleep = (milliseconds: number) =>
  new Promise<void>((resolve) => setTimeout(resolve, milliseconds));

export async function withRetry<T>(
  operation: (attempt: number) => Promise<T>,
  options: RetryOptions,
): Promise<T> {
  if (!Number.isInteger(options.maxAttempts) || options.maxAttempts < 1) {
    throw new RangeError("maxAttempts must be a positive integer.");
  }
  if (!Number.isFinite(options.initialDelayMs) || options.initialDelayMs < 0) {
    throw new RangeError("initialDelayMs must be a non-negative number.");
  }

  const wait = options.wait ?? sleep;
  for (let attempt = 1; attempt <= options.maxAttempts; attempt += 1) {
    try {
      return await operation(attempt);
    } catch (error) {
      if (!options.isRetryable(error)) {
        throw error;
      }
      if (attempt === options.maxAttempts) {
        throw new RetryExhaustedError(attempt);
      }

      const delayMs = options.initialDelayMs * 2 ** (attempt - 1);
      options.onRetry?.(
        attempt,
        delayMs,
        error instanceof Error ? error : new Error("Unknown transient failure."),
      );
      await wait(delayMs);
    }
  }

  throw new RetryExhaustedError(options.maxAttempts);
}

export function isTransientServiceError(
  error: unknown,
): error is TransientServiceError {
  return error instanceof TransientServiceError;
}

export async function runModelFallback(events: ScenarioEvent[]): Promise<string> {
  const primary = RunnableLambda.from<{ message: string }, string>(async () => {
    events.push({
      status: "info",
      title: "Primary model",
      detail: "Sending request to the primary provider (simulated).",
      attempt: 1,
    });
    throw new TransientServiceError("Simulated HTTP 503: service unavailable.");
  });
  const fallback = RunnableLambda.from<{ message: string }, string>(async () => {
    events.push({
      status: "success",
      title: "Fallback model",
      detail: "Fallback provider completed the request (simulated).",
      attempt: 1,
    });
    return "The request completed using the fallback model.";
  });
  const resilientModel = primary.withFallbacks([fallback]);
  const result = await resilientModel.invoke({ message: "reliability demo" });

  events.splice(1, 0, {
    status: "fallback",
    title: "Primary failed; switching provider",
    detail:
      "Simulated HTTP 503: service unavailable. LangChain invoked the fallback runnable.",
  });
  return result;
}

export async function runRetryScenario(
  events: ScenarioEvent[],
  alwaysFail: boolean,
): Promise<string> {
  try {
    const result = await withRetry(
      async (attempt) => {
        if (alwaysFail || attempt < 3) {
          events.push({
            status: "failure",
            title: "Simulated tool call failed",
            detail: "Temporary upstream service error.",
            attempt,
          });
          throw new TransientServiceError("Simulated HTTP 503.");
        }

        events.push({
          status: "success",
          title: "Tool recovered",
          detail: "The simulated tool returned a result.",
          attempt,
        });
        return "The tool succeeded within the retry budget.";
      },
      {
        maxAttempts: 3,
        initialDelayMs: 250,
        isRetryable: isTransientServiceError,
        onRetry: (attempt, delayMs) => {
          events.push({
            status: "retry",
            title: "Scheduling bounded retry",
            detail: `Retrying in ${delayMs} ms; ${3 - attempt} attempt(s) remain.`,
            attempt,
          });
        },
      },
    );
    return result;
  } catch (error) {
    if (error instanceof RetryExhaustedError) {
      events.push({
        status: "failure",
        title: "Retry budget exhausted",
        detail: `Stopped after ${error.attempts} attempts; no further calls were made.`,
        attempt: error.attempts,
      });
      return "The request could not be completed. The retry limit was reached.";
    }
    throw error;
  }
}
