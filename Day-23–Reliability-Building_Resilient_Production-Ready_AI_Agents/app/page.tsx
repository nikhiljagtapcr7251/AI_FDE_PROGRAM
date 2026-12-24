"use client";

import { useState } from "react";

type ScenarioId = "model-fallback" | "tool-retry" | "retry-exhaustion";
type EventStatus = "info" | "retry" | "success" | "fallback" | "failure";

type TimelineEvent = {
  status: EventStatus;
  title: string;
  detail: string;
  attempt?: number;
};

type ScenarioResult = {
  scenario: ScenarioId;
  outcome: "recovered" | "degraded";
  summary: string;
  events: TimelineEvent[];
};

function isScenarioResult(value: unknown): value is ScenarioResult {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const candidate = value as Record<string, unknown>;
  return (
    (candidate.scenario === "model-fallback" ||
      candidate.scenario === "tool-retry" ||
      candidate.scenario === "retry-exhaustion") &&
    (candidate.outcome === "recovered" || candidate.outcome === "degraded") &&
    typeof candidate.summary === "string" &&
    Array.isArray(candidate.events) &&
    candidate.events.every(
      (event) =>
        typeof event === "object" &&
        event !== null &&
        "title" in event &&
        typeof event.title === "string" &&
        "detail" in event &&
        typeof event.detail === "string",
    )
  );
}

const scenarios: {
  id: ScenarioId;
  label: string;
  description: string;
  metric: string;
}[] = [
  {
    id: "model-fallback",
    label: "Model fallback",
    description: "Primary model is unavailable; switch to a fallback.",
    metric: "2 providers",
  },
  {
    id: "tool-retry",
    label: "Tool retry",
    description: "A flaky tool recovers before the attempt budget runs out.",
    metric: "3 attempts max",
  },
  {
    id: "retry-exhaustion",
    label: "Graceful degradation",
    description: "Keep retrying only to the limit, then return a safe failure.",
    metric: "Bounded retries",
  },
];

export default function Home() {
  const [selected, setSelected] = useState<ScenarioId>("model-fallback");
  const [result, setResult] = useState<ScenarioResult | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runScenario() {
    setIsRunning(true);
    setError(null);
    setResult(null);

    try {
      const response = await fetch("/api/reliability", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario: selected }),
      });
      const payload: unknown = await response.json();

      if (!response.ok) {
        const message =
          typeof payload === "object" &&
          payload !== null &&
          "error" in payload &&
          typeof payload.error === "string"
            ? payload.error
            : "The scenario could not be run.";
        throw new Error(message);
      }

      if (!isScenarioResult(payload)) {
        throw new Error("The server returned an invalid scenario result.");
      }
      setResult(payload);
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "The scenario could not be run.",
      );
    } finally {
      setIsRunning(false);
    }
  }

  const activeScenario = scenarios.find((scenario) => scenario.id === selected)!;

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="Agent Reliability Lab home">
          <span className="brand-mark">R</span>
          <span>Reliability Lab</span>
        </a>
        <span className="topbar-note">
          <span className="live-dot" />
          Local simulation · no API keys
        </span>
      </header>

      <section className="hero">
        <p className="eyebrow">DAY 23 / RESILIENCE PATTERNS</p>
        <h1>Build agents that recover.</h1>
        <p className="hero-copy">
          Watch what happens when a model or tool fails—and how fallbacks,
          bounded retries, and graceful degradation keep a workflow dependable.
        </p>
        <div className="hero-tags">
          <span>Inspired by LangChain LangChat</span>
          <span>Deterministic scenarios</span>
          <span>No external calls</span>
        </div>
      </section>

      <section className="workspace" aria-label="Reliability scenarios">
        <div className="scenario-panel">
          <div className="section-heading">
            <div>
              <p className="eyebrow">CHOOSE A FAILURE MODE</p>
              <h2>Resilience scenarios</h2>
            </div>
            <span className="step-count">01 — 03</span>
          </div>

          <div className="scenario-list">
            {scenarios.map((scenario, index) => (
              <button
                className={`scenario-card ${selected === scenario.id ? "selected" : ""}`}
                key={scenario.id}
                onClick={() => {
                  setSelected(scenario.id);
                  setResult(null);
                  setError(null);
                }}
                aria-pressed={selected === scenario.id}
              >
                <span className="scenario-number">0{index + 1}</span>
                <span className="scenario-content">
                  <span className="scenario-title">{scenario.label}</span>
                  <span className="scenario-description">
                    {scenario.description}
                  </span>
                </span>
                <span className="scenario-metric">{scenario.metric}</span>
                <span className="chevron" aria-hidden="true">
                  →
                </span>
              </button>
            ))}
          </div>

          <div className="run-row">
            <div className="run-caption">
              <span className="run-icon">↗</span>
              <span>
                <strong>{activeScenario.label}</strong>
                <small>Ready to run · simulated responses</small>
              </span>
            </div>
            <button
              className="run-button"
              onClick={runScenario}
              disabled={isRunning}
            >
              {isRunning ? (
                <>
                  <span className="spinner" />
                  Running…
                </>
              ) : (
                <>
                  Run scenario <span aria-hidden="true">→</span>
                </>
              )}
            </button>
          </div>
        </div>

        <aside className="principle-panel">
          <p className="eyebrow">RELIABILITY PRINCIPLE</p>
          <div className="principle-mark">“</div>
          <blockquote>
            A retry is useful only when the failure is transient, the attempt is
            bounded, and repeating the action is safe.
          </blockquote>
          <div className="principle-divider" />
          <div className="principle-detail">
            <span className="detail-icon">✓</span>
            <span>
              <strong>Retry selectively</strong>
              <small>Don’t retry invalid requests or permanent errors.</small>
            </span>
          </div>
          <div className="principle-detail">
            <span className="detail-icon">↘</span>
            <span>
              <strong>Bound every loop</strong>
              <small>Set a maximum attempt count and an overall timeout.</small>
            </span>
          </div>
        </aside>
      </section>

      <section className="output-panel" aria-live="polite">
        <div className="output-header">
          <div>
            <p className="eyebrow">EXECUTION TRACE</p>
            <h2>{result ? "Scenario result" : "Your run will appear here"}</h2>
          </div>
          {result && (
            <span className={`outcome-pill ${result.outcome}`}>
              <span className="outcome-dot" />
              {result.outcome === "recovered" ? "Recovered" : "Degraded safely"}
            </span>
          )}
        </div>

        {error ? (
          <div className="empty-state error-state">
            <span className="empty-icon">!</span>
            <p>{error}</p>
          </div>
        ) : result ? (
          <>
            <p className="result-summary">{result.summary}</p>
            <ol className="timeline">
              {result.events.map((event, index) => (
                <li className="timeline-event" key={`${event.title}-${index}`}>
                  <span className={`event-marker ${event.status}`}>
                    {event.status === "success"
                      ? "✓"
                      : event.status === "failure"
                        ? "×"
                        : event.status === "fallback"
                          ? "↪"
                          : event.status === "retry"
                            ? "↻"
                            : "·"}
                  </span>
                  <span className="event-copy">
                    <strong>
                      {event.title}
                      {event.attempt ? (
                        <span className="attempt-label">
                          Attempt {event.attempt}
                        </span>
                      ) : null}
                    </strong>
                    <small>{event.detail}</small>
                  </span>
                </li>
              ))}
            </ol>
          </>
        ) : (
          <div className="empty-state">
            <span className="empty-icon">⌁</span>
            <p>
              Choose a failure mode, then run it to inspect each recovery step.
            </p>
          </div>
        )}
      </section>

      <footer className="footer">
        <span>Reliability is designed—not assumed.</span>
        <span>All providers and failures in this POC are simulated.</span>
      </footer>
    </main>
  );
}
