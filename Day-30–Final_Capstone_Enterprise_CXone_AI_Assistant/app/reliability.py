from __future__ import annotations

import threading
import time
from collections import defaultdict
from typing import Any, Literal

BreakerState = Literal["closed", "open", "half_open"]


class CircuitBreaker:
    """Thread-safe circuit breaker (Day 23 Reliability pattern).

    Transitions: closed -> open (after failure_threshold consecutive failures)
                 open -> half_open (after cooldown_seconds elapsed)
                 half_open -> closed (on success) or open (on failure)
    """

    def __init__(
        self,
        name: str,
        *,
        failure_threshold: int = 3,
        cooldown_seconds: float = 30.0,
    ) -> None:
        self.name = name
        self.failure_threshold = max(1, failure_threshold)
        self.cooldown_seconds = max(0.1, cooldown_seconds)
        self._lock = threading.RLock()
        self._state: BreakerState = "closed"
        self._consecutive_failures = 0
        self._opened_at: float | None = None
        self._total_successes = 0
        self._total_failures = 0
        self._total_short_circuits = 0

    def allow_request(self) -> bool:
        with self._lock:
            if self._state == "closed":
                return True
            if self._state == "open":
                if (
                    self._opened_at is not None
                    and (time.monotonic() - self._opened_at) >= self.cooldown_seconds
                ):
                    self._state = "half_open"
                    return True
                self._total_short_circuits += 1
                return False
            # half_open permits a single probe
            return True

    def record_success(self) -> None:
        with self._lock:
            self._total_successes += 1
            self._consecutive_failures = 0
            self._state = "closed"
            self._opened_at = None

    def record_failure(self) -> None:
        with self._lock:
            self._total_failures += 1
            self._consecutive_failures += 1
            if (
                self._state == "half_open"
                or self._consecutive_failures >= self.failure_threshold
            ):
                self._state = "open"
                self._opened_at = time.monotonic()

    def reset(self) -> None:
        with self._lock:
            self._state = "closed"
            self._consecutive_failures = 0
            self._opened_at = None

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "name": self.name,
                "state": self._state,
                "consecutive_failures": self._consecutive_failures,
                "failure_threshold": self.failure_threshold,
                "cooldown_seconds": self.cooldown_seconds,
                "total_successes": self._total_successes,
                "total_failures": self._total_failures,
                "total_short_circuits": self._total_short_circuits,
            }


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 2)


class MetricsCollector:
    """In-process observability collector (Day 19 Tracing & Metrics)."""

    def __init__(self, *, max_samples: int = 500) -> None:
        self._lock = threading.RLock()
        self._max_samples = max_samples
        self._workflow_latencies_ms: list[float] = []
        self._node_latencies_ms: dict[str, list[float]] = defaultdict(list)
        self._status_counts: dict[str, int] = defaultdict(int)
        self._fallback_count = 0
        self._blocked_count = 0
        self._requests_total = 0

    def record_workflow(
        self,
        *,
        status: str,
        duration_ms: float,
        fallback_used: bool,
        workflow_trace: list[dict[str, Any]],
    ) -> None:
        with self._lock:
            self._requests_total += 1
            self._status_counts[status] += 1
            if fallback_used:
                self._fallback_count += 1
            if status == "blocked":
                self._blocked_count += 1

            self._workflow_latencies_ms.append(round(duration_ms, 2))
            if len(self._workflow_latencies_ms) > self._max_samples:
                self._workflow_latencies_ms.pop(0)

            for item in workflow_trace:
                node = str(item.get("node", "unknown"))
                ms = float(item.get("duration_ms", 0.0))
                bucket = self._node_latencies_ms[node]
                bucket.append(ms)
                if len(bucket) > self._max_samples:
                    bucket.pop(0)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            node_stats = {
                node: {
                    "calls": len(vals),
                    "avg_ms": round(sum(vals) / len(vals), 2),
                    "p95_ms": _percentile(vals, 95),
                }
                for node, vals in sorted(self._node_latencies_ms.items())
            }
            return {
                "requests_total": self._requests_total,
                "status_counts": dict(self._status_counts),
                "fallback_count": self._fallback_count,
                "blocked_count": self._blocked_count,
                "workflow_latency_ms": {
                    "p50": _percentile(self._workflow_latencies_ms, 50),
                    "p95": _percentile(self._workflow_latencies_ms, 95),
                    "max": round(max(self._workflow_latencies_ms), 2)
                    if self._workflow_latencies_ms
                    else 0.0,
                },
                "node_latency_ms": node_stats,
            }
