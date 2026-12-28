from __future__ import annotations

import json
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


class TestAcceptanceScenarios(unittest.TestCase):
    """Step 1: Execute predefined business acceptance scenarios (ACC-01..ACC-05)."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.client = TestClient(
            create_app(
                Settings(
                    db_path=Path(self._tmp.name) / "acceptance.db",
                    mcp_enabled=True,
                    enable_fault_injection=True,
                )
            )
        )
        raw = (DAY28_ROOT / "data" / "acceptance_scenarios.json").read_text(
            encoding="utf-8"
        )
        self.scenarios = {item["id"]: item for item in json.loads(raw)}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_acc_01_retail_voice_crm(self) -> None:
        sc = self.scenarios["ACC-01"]
        exp = sc["expected"]
        res = self.client.post("/api/v1/solutions/generate", json=sc["input"])
        self.assertEqual(res.status_code, 201)
        body = res.json()

        self.assertEqual(body["status"], exp["status"])
        self.assertGreaterEqual(len(body["sources"]), exp["min_sources"])
        self.assertGreaterEqual(
            len(body["recommendations"]), exp["min_recommendations"]
        )
        self.assertGreaterEqual(len(body["checklist"]), exp["min_checklist"])
        self.assertEqual(
            body["human_approval_required"], exp["human_approval_required"]
        )

        sids = [s["source_id"] for s in body["sources"]]
        for prefix in exp["required_source_prefixes"]:
            self.assertTrue(
                any(sid.startswith(prefix) for sid in sids),
                f"Expected source prefix '{prefix}' in {sids}",
            )
        chk_ids = {c["id"] for c in body["checklist"]}
        for cid in exp["required_checklist_ids"]:
            self.assertIn(cid, chk_ids)

        nodes = [n["node"] for n in body["workflow_trace"]]
        for node in exp["required_nodes"]:
            self.assertIn(node, nodes)

    def test_acc_02_healthcare_hipaa_omnichannel(self) -> None:
        sc = self.scenarios["ACC-02"]
        exp = sc["expected"]
        res = self.client.post("/api/v1/solutions/generate", json=sc["input"])
        self.assertEqual(res.status_code, 201)
        body = res.json()

        self.assertEqual(body["status"], exp["status"])
        self.assertEqual(
            body["structured_requirements"]["data_classification"],
            exp["data_classification"],
        )
        self.assertGreaterEqual(
            len(body["recommendations"]), exp["min_recommendations"]
        )
        sids = [s["source_id"] for s in body["sources"]]
        for prefix in exp["required_source_prefixes"]:
            self.assertTrue(any(sid.startswith(prefix) for sid in sids))
        chk_ids = {c["id"] for c in body["checklist"]}
        for cid in exp["required_checklist_ids"]:
            self.assertIn(cid, chk_ids)

    def test_acc_03_finserv_pci_multiturn_refinement(self) -> None:
        sc = self.scenarios["ACC-03"]
        exp = sc["expected"]
        t1 = self.client.post("/api/v1/solutions/generate", json=sc["input"])
        self.assertEqual(t1.status_code, 201)
        d1 = t1.json()
        self.assertEqual(d1["status"], exp["turn_1_status"])

        t2 = self.client.post(
            "/api/v1/assistant/chat",
            json={"session_id": d1["session_id"], "message": sc["follow_up_message"]},
        )
        self.assertEqual(t2.status_code, 200)
        d2 = t2.json()
        sr = d2["structured_requirements"]
        for ch in exp["turn_2_channels"]:
            self.assertIn(ch, sr["channels"])
        for sys_name in exp["turn_2_must_contain_systems"]:
            self.assertIn(sys_name, sr["systems"])
        for sys_name in exp["turn_2_must_not_contain_systems"]:
            self.assertNotIn(sys_name, sr["systems"])
        for tag in exp["turn_2_compliance"]:
            self.assertIn(tag, sr["compliance"])

        chk_ids = {c["id"] for c in d2["checklist"]}
        for cid in exp["required_checklist_ids"]:
            self.assertIn(cid, chk_ids)

        detail = self.client.get(f"/api/v1/sessions/{d1['session_id']}").json()
        self.assertEqual(len(detail["messages"]), exp["expected_message_count"])

    def test_acc_04_clarification_loop(self) -> None:
        sc = self.scenarios["ACC-04"]
        exp = sc["expected"]
        t1 = self.client.post("/api/v1/solutions/generate", json=sc["input"])
        self.assertEqual(t1.status_code, 201)
        d1 = t1.json()
        self.assertEqual(d1["status"], exp["turn_1_status"])
        nodes1 = [n["node"] for n in d1["workflow_trace"]]
        for n in exp["turn_1_nodes_include"]:
            self.assertIn(n, nodes1)
        for n in exp["turn_1_nodes_exclude"]:
            self.assertNotIn(n, nodes1)

        t2 = self.client.post(
            "/api/v1/assistant/chat",
            json={"session_id": d1["session_id"], "message": sc["follow_up_message"]},
        )
        self.assertEqual(t2.status_code, 200)
        d2 = t2.json()
        self.assertEqual(d2["status"], exp["turn_2_status"])
        self.assertGreaterEqual(
            len(d2["recommendations"]), exp["turn_2_min_recommendations"]
        )

    def test_acc_05_human_review_single_decision(self) -> None:
        sc_base = self.scenarios["ACC-01"]
        sc_rev = self.scenarios["ACC-05"]
        exp = sc_rev["expected"]
        created = self.client.post(
            "/api/v1/solutions/generate", json=sc_base["input"]
        ).json()
        pid = created["proposal_id"]

        d1 = self.client.post(
            f"/api/v1/solutions/{pid}/decision", json=sc_rev["decision"]
        )
        self.assertEqual(d1.status_code, exp["first_decision_status"])
        self.assertEqual(d1.json()["status"], exp["resulting_status"])

        d2 = self.client.post(
            f"/api/v1/solutions/{pid}/decision",
            json={"decision": "rejected", "reviewer": "other@example.test"},
        )
        self.assertEqual(d2.status_code, exp["second_decision_status"])
        self.assertEqual(d2.json()["error_code"], exp["second_decision_error_code"])


if __name__ == "__main__":
    unittest.main()
