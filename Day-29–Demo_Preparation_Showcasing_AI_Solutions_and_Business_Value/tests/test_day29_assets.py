from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

DAY29_ROOT = Path(__file__).resolve().parents[1]
DAY27_ROOT = (
    DAY29_ROOT.parent / "Day-27–Capstone_Integration_Building_an_End-to-End_AI_Solution"
)
if str(DAY27_ROOT) not in sys.path:
    sys.path.insert(0, str(DAY27_ROOT))

from app.rag import RAGPipeline  # noqa: E402


class TestDay29DemoAssets(unittest.TestCase):
    """CI-safe validation of Day-29 deck, docs, live rehearsal evidence, and fallback."""

    def test_required_deliverables_exist(self) -> None:
        required = [
            "README.md",
            ".env.live.example",
            "presentation/DEMO_DECK.html",
            "docs/DEMO_DECK_OUTLINE.md",
            "docs/DEMO_SCRIPT_8_TO_10_MIN.md",
            "docs/BUSINESS_VALUE_AND_METRICS.md",
            "docs/INDIVIDUAL_CONTRIBUTIONS.md",
            "docs/DEMO_CHECKLIST.md",
            "scripts/start_live_demo.ps1",
            "scripts/run_live_rehearsal.py",
            "reports/live_rehearsal_report.json",
        ]
        for rel in required:
            path = DAY29_ROOT / rel
            self.assertTrue(path.exists(), f"Missing deliverable: {rel}")

    def test_presentation_deck_has_12_slides_and_controls(self) -> None:
        html = (DAY29_ROOT / "presentation" / "DEMO_DECK.html").read_text(
            encoding="utf-8"
        )
        self.assertEqual(html.count('<section class="slide'), 12)
        self.assertIn("toggleTimer", html)
        self.assertIn("gemma4:latest", html)
        self.assertIn("embeddinggemma:latest", html)

    def test_live_rehearsal_report_captures_real_stack_evidence(self) -> None:
        report = json.loads(
            (DAY29_ROOT / "reports" / "live_rehearsal_report.json").read_text(
                encoding="utf-8"
            )
        )
        stack = report["live_stack"]
        self.assertEqual(stack["rag_backend"], "ollama")
        self.assertEqual(stack["embedding_model"], "embeddinggemma:latest")
        self.assertEqual(stack["vector_dim"], 768)
        self.assertGreaterEqual(stack["vector_docs_embedded"], 10)
        self.assertEqual(stack["llm_model"], "gemma4:latest")
        self.assertEqual(stack["mcp_server_status"], "available")

        db = report["sqlite_persistence"]
        self.assertGreaterEqual(db["sessions"], 5)
        self.assertGreaterEqual(db["proposals"], 6)
        self.assertGreaterEqual(db["audit_logs"], 6)

        self.assertEqual(report["guardrail_check"]["status"], "blocked")
        self.assertTrue(report["mcp_outage_check"]["fallback_used"])

        by_id = {s["scenario_id"]: s for s in report["scenarios"]}
        self.assertEqual(by_id["retail-voice-crm"]["human_decision"], "approved")
        self.assertEqual(
            by_id["clarification-vague-brief"]["status"], "needs_clarification"
        )
        self.assertIn("chat", by_id["finserv-pci-multiturn"]["turn_2"]["channels"])

    def test_ollama_rag_backend_falls_back_gracefully_when_unreachable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rag = RAGPipeline(
                DAY27_ROOT / "data" / "knowledge_base.json",
                backend="ollama",
                persist_dir=Path(tmp),
                ollama_base_url="http://127.0.0.1:19999",
                ollama_timeout_seconds=1.0,
            )
            # Falls back cleanly to local TF-IDF without crashing
            self.assertEqual(rag.backend, "local")
            sources, excluded = rag.search("PCI-DSS DTMF masking", top_k=3)
            self.assertGreaterEqual(len(sources), 1)
            self.assertGreaterEqual(excluded, 1)


if __name__ == "__main__":
    unittest.main()
