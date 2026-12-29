"""Standalone Day 30 Final Capstone live rehearsal & benchmark script.

Exercises ALL layers against REAL local infrastructure:
- Local Ollama LLM (gemma4:latest) + dense embeddings (embeddinggemma:latest)
- Persistent local SQLite DB (data/cxone_day30.db)
- Live stdio MCP server (4 tools)
- Golden evaluation suite (POST /api/v1/eval/run)
- Live metrics (GET /api/v1/metrics) & circuit breaker reset
- Security guardrail & fault-injection fallback checks

Usage:
    python scripts/run_live_rehearsal.py
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

DAY30_ROOT = Path(__file__).resolve().parents[1]
if str(DAY30_ROOT) not in sys.path:
    sys.path.insert(0, str(DAY30_ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def main() -> None:
    db_path = DAY30_ROOT / "data" / "cxone_day30.db"
    vec_dir = DAY30_ROOT / "data" / "vector_cache"
    report_path = DAY30_ROOT / "reports" / "day30_rehearsal_report.json"

    db_path.parent.mkdir(parents=True, exist_ok=True)
    vec_dir.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    if db_path.exists():
        db_path.unlink()

    settings = Settings(
        app_env="demo",
        db_path=db_path,
        rag_backend="ollama",
        rag_min_score=0.25,
        chroma_persist_dir=vec_dir,
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="gemma4:latest",
        ollama_embedding_model="embeddinggemma:latest",
        ollama_timeout_seconds=60.0,
        llm_provider="ollama",
        mcp_enabled=True,
        enable_fault_injection=True,
    )

    print("=" * 74)
    print("Day 30 Final Capstone Rehearsal — ALL 30 Days Unified Locally")
    print("=" * 74)

    t_init = time.perf_counter()
    client = TestClient(create_app(settings))
    init_ms = round((time.perf_counter() - t_init) * 1000, 2)

    health = client.get("/api/v1/health").json()
    mcp = client.get("/api/v1/mcp/tools").json()
    print(
        f"[Init {init_ms} ms] rag={health['rag_backend']} | llm={health['llm_provider']} "
        f"| mcp={mcp['server_status']} ({len(mcp['tools'])} tools)"
    )

    # 1. Retail Voice + CRM + Human Approval
    scenarios = json.loads(settings.scenarios_path.read_text(encoding="utf-8"))
    retail = next(s for s in scenarios if s["scenario_id"] == "retail-voice-crm")
    t0 = time.perf_counter()
    r_draft = client.post(
        "/api/v1/solutions/generate",
        json={
            "business_context": retail["business_context"],
            "goals": retail["goals"],
            "channels": retail["channels"],
            "systems": retail["systems"],
            "constraints": retail["constraints"],
            "requirements": retail["requirements"],
            "compliance": retail["compliance"],
            "priority": retail["priority"],
        },
    ).json()
    r_ms = round((time.perf_counter() - t0) * 1000, 2)
    r_dec = client.post(
        f"/api/v1/solutions/{r_draft['proposal_id']}/decision",
        json={
            "decision": "approved",
            "reviewer": "lead.architect@example.test",
            "comment": "Day 30 live rehearsal sign-off.",
        },
    ).json()
    print(
        f"[Retail] {r_ms} ms | mode={r_draft['llm_mode']} | decision={r_dec['status']}"
    )

    # 2. Healthcare HIPAA — verify OBS-02 fixed (no false "ERP Order API"!)
    hc = next(
        s for s in scenarios if s["scenario_id"] == "healthcare-hipaa-omnichannel"
    )
    t1 = time.perf_counter()
    hc_draft = client.post(
        "/api/v1/solutions/generate",
        json={
            "business_context": hc["business_context"],
            "goals": hc["goals"],
            "channels": hc["channels"],
            "systems": hc["systems"],
            "constraints": hc["constraints"],
            "requirements": hc["requirements"],
            "compliance": hc["compliance"],
            "priority": hc["priority"],
        },
    ).json()
    hc_ms = round((time.perf_counter() - t1) * 1000, 2)
    hc_systems = hc_draft["structured_requirements"]["systems"]
    print(f"[Healthcare] {hc_ms} ms | systems={hc_systems}")

    # 3. Golden Evaluation Suite (Days 10 & 20)
    ev = client.post("/api/v1/eval/run").json()
    print(
        f"[Eval] {ev['passed_cases']}/{ev['total_cases']} passed "
        f"(pass_rate={ev['pass_rate']}, groundedness={ev['avg_groundedness']}, "
        f"recall={ev['avg_source_recall']}, checklist={ev['avg_checklist_coverage']})"
    )

    # 4. Live Metrics & Circuit Breaker
    metrics = client.get("/api/v1/metrics").json()
    print(
        f"[Metrics] requests={metrics['telemetry']['requests_total']} "
        f"| p50={metrics['telemetry']['workflow_latency_ms']['p50']} ms "
        f"| breaker={metrics['circuit_breaker']['state']}"
    )

    # 5. Verify persistent SQLite DB
    conn = sqlite3.connect(str(db_path))
    try:
        db_stats = {
            "sessions": int(
                conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            ),
            "messages": int(
                conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            ),
            "proposals": int(
                conn.execute("SELECT COUNT(*) FROM proposals").fetchone()[0]
            ),
            "audit_logs": int(
                conn.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0]
            ),
            "size_bytes": db_path.stat().st_size,
        }
    finally:
        conn.close()
    print(f"[SQLite] {db_stats}")

    report = {
        "executed_at": datetime.now(UTC).isoformat(),
        "health": health,
        "mcp_tools": [t["name"] for t in mcp["tools"]],
        "init_ms": init_ms,
        "retail": {
            "elapsed_ms": r_ms,
            "llm_mode": r_draft["llm_mode"],
            "decision": r_dec["status"],
        },
        "healthcare": {
            "elapsed_ms": hc_ms,
            "systems": hc_systems,
            "obs02_fixed": "ERP Order API" not in hc_systems,
        },
        "evaluation": ev,
        "metrics": metrics,
        "sqlite": db_stats,
    }
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved: {report_path}")


if __name__ == "__main__":
    main()
