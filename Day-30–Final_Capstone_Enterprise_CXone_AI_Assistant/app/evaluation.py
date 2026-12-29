from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.graph import CapstoneOrchestrator
from app.schemas import RequirementIntakeRequest


def run_evaluation(
    orchestrator: CapstoneOrchestrator,
    dataset_path: Path,
) -> dict[str, Any]:
    """Run RAGAS-inspired golden dataset evaluation & regression check (Days 10 & 20).

    Scores each case on:
    - status_accuracy: matches expected workflow outcome (draft / needs_clarification / blocked)
    - source_recall: fraction of expected source prefixes retrieved
    - groundedness: fraction of recommendation citations backed by retrieved trusted sources
    - checklist_coverage: fraction of expected MCP checklist IDs present
    - classification_match: data classification accuracy
    - no_false_positive_systems: absence of known false-positive systems (DEF-06, OBS-02)
    """
    started = time.perf_counter()
    cases: list[dict[str, Any]] = json.loads(dataset_path.read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []

    for case in cases:
        intake = RequirementIntakeRequest.model_validate(case["input"])
        draft = orchestrator.run(
            session_id=f"eval-{case['id']}",
            turn_number=1,
            raw_message=intake.business_context,
            explicit_intake=intake,
            role="engineer",
        )

        status_ok = draft.status == case["expected_status"]
        classification_ok = (
            draft.structured_requirements.data_classification
            == case["expected_classification"]
        )

        retrieved_ids = {s.source_id for s in draft.sources}
        exp_prefixes: list[str] = case.get("expected_source_prefixes", [])
        if exp_prefixes:
            hits = sum(
                1
                for pref in exp_prefixes
                if any(sid.startswith(pref) for sid in retrieved_ids)
            )
            source_recall = round(hits / len(exp_prefixes), 3)
        else:
            source_recall = 1.0

        # Groundedness: every recommendation citation must belong to retrieved_ids
        total_cites = 0
        valid_cites = 0
        for rec in draft.recommendations:
            for sid in rec.source_ids:
                total_cites += 1
                if sid in retrieved_ids:
                    valid_cites += 1
        groundedness = (
            round(valid_cites / total_cites, 3)
            if total_cites > 0
            else (1.0 if draft.status in {"needs_clarification", "blocked"} else 0.0)
        )

        exp_chk: list[str] = case.get("expected_checklist_ids", [])
        chk_ids = {c.id for c in draft.checklist}
        if exp_chk:
            chk_hits = sum(1 for cid in exp_chk if cid in chk_ids)
            checklist_coverage = round(chk_hits / len(exp_chk), 3)
        else:
            checklist_coverage = 1.0

        forbidden_sys = set(case.get("must_not_contain_systems", []))
        actual_sys = set(draft.structured_requirements.systems)
        no_fp_sys = len(forbidden_sys.intersection(actual_sys)) == 0

        passed = (
            status_ok
            and classification_ok
            and source_recall >= 1.0
            and groundedness >= 1.0
            and checklist_coverage >= 1.0
            and no_fp_sys
        )

        results.append(
            {
                "id": case["id"],
                "name": case["name"],
                "passed": passed,
                "status": draft.status,
                "expected_status": case["expected_status"],
                "status_ok": status_ok,
                "classification_ok": classification_ok,
                "source_recall": source_recall,
                "groundedness": groundedness,
                "checklist_coverage": checklist_coverage,
                "no_false_positive_systems": no_fp_sys,
                "actual_systems": draft.structured_requirements.systems,
            }
        )

    total = max(len(results), 1)
    passed_count = sum(1 for r in results if r["passed"])
    return {
        "evaluated_at": datetime.now(UTC).isoformat(),
        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
        "total_cases": len(results),
        "passed_cases": passed_count,
        "pass_rate": round(passed_count / total, 3),
        "avg_groundedness": round(sum(r["groundedness"] for r in results) / total, 3),
        "avg_source_recall": round(sum(r["source_recall"] for r in results) / total, 3),
        "avg_checklist_coverage": round(
            sum(r["checklist_coverage"] for r in results) / total, 3
        ),
        "cases": results,
    }
