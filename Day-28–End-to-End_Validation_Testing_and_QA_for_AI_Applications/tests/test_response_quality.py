from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

DAY28_ROOT = Path(__file__).resolve().parents[1]
DAY27_ROOT = (
    DAY28_ROOT.parent / "Day-27–Capstone_Integration_Building_an_End-to-End_AI_Solution"
)
if str(DAY27_ROOT) not in sys.path:
    sys.path.insert(0, str(DAY27_ROOT))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


class TestAIResponseQuality(unittest.TestCase):
    """Step 6: Groundedness, citation integrity, relevance, and completeness checks."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.client = TestClient(
            create_app(
                Settings(
                    db_path=Path(self._tmp.name) / "quality.db",
                    mcp_enabled=True,
                )
            )
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_quality_citations_are_100_percent_grounded_and_trusted(self) -> None:
        res = self.client.post(
            "/api/v1/solutions/generate",
            json={
                "business_context": "Enterprise voice, chat, and SMS contact center integrating Salesforce and ServiceNow with PCI-DSS and HIPAA.",
                "goals": ["Improve FCR and maintain strict security controls"],
                "channels": ["voice", "chat", "sms"],
                "systems": [
                    "Salesforce Service Cloud",
                    "ServiceNow",
                    "Payment Gateway",
                ],
                "compliance": ["PCI-DSS", "HIPAA"],
                "priority": "critical",
            },
        )
        self.assertEqual(res.status_code, 201)
        body = res.json()

        retrieved_ids = {s["source_id"] for s in body["sources"]}
        self.assertGreaterEqual(len(retrieved_ids), 2)
        self.assertNotIn("untrusted-external-snippet-v0", retrieved_ids)

        # Every recommendation citation must belong to retrieved_ids (zero hallucinated refs)
        for rec in body["recommendations"]:
            self.assertGreaterEqual(len(rec["source_ids"]), 1)
            for sid in rec["source_ids"]:
                self.assertIn(sid, retrieved_ids)

        # Completeness assertions
        self.assertGreaterEqual(len(body["architecture_components"]), 4)
        self.assertGreaterEqual(len(body["phased_plan"]), 4)
        self.assertGreaterEqual(len(body["assumptions"]), 1)
        self.assertGreaterEqual(len(body["open_questions"]), 1)
        self.assertGreaterEqual(len(body["risks"]), 1)
        self.assertTrue(body["human_approval_required"])

        # Compliance guidance actually present
        combined_text = " ".join(
            [body["summary"], *(r["recommendation"] for r in body["recommendations"])]
        ).casefold()
        self.assertIn("pci", combined_text)
        self.assertIn("hipaa", combined_text)

    def test_quality_okta_sso_does_not_duplicate_generic_enterprise_sso(self) -> None:
        """Regression guard for DEF-06."""
        res = self.client.post(
            "/api/v1/requirements/intake",
            json={
                "business_context": "Banking voice contact center using Okta SSO.",
                "systems": ["Okta SSO"],
            },
        )
        self.assertEqual(res.status_code, 200)
        systems = res.json()["structured"]["systems"]
        self.assertIn("Okta SSO", systems)
        self.assertNotIn("Enterprise SSO", systems)


if __name__ == "__main__":
    unittest.main()
