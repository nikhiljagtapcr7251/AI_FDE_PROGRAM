from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class TestMCPIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        settings = Settings(
            db_path=Path(self._tmp.name) / "mcp_test.db",
            mcp_enabled=True,
            mcp_timeout_seconds=15.0,
            enable_fault_injection=True,
        )
        self.client = TestClient(create_app(settings))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_live_mcp_server_lists_expected_tools(self) -> None:
        res = self.client.get("/api/v1/mcp/tools")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["server_status"], "available")
        names = {t["name"] for t in body["tools"]}
        self.assertIn("search_cxone_docs", names)
        self.assertIn("get_implementation_checklist", names)
        self.assertIn("validate_integration_boundary", names)
        self.assertIn("get_document_by_id", names)

    def test_live_mcp_checklist_and_boundary_calls(self) -> None:
        chk = self.client.post(
            "/api/v1/mcp/tools/call",
            json={
                "tool_name": "get_implementation_checklist",
                "arguments": {
                    "phase": "all",
                    "channels": ["voice", "chat"],
                    "compliance_tags": ["PCI-DSS"],
                },
                "role": "engineer",
            },
        )
        self.assertEqual(chk.status_code, 200)
        chk_body = chk.json()
        self.assertEqual(chk_body["status"], "ok")
        self.assertFalse(chk_body["fallback_used"])
        ids = {item["id"] for item in chk_body["output"]["items"]}
        self.assertIn("CHK-VOX-01", ids)
        self.assertIn("CHK-DIG-01", ids)
        self.assertIn("CHK-PCI-01", ids)

        bnd = self.client.post(
            "/api/v1/mcp/tools/call",
            json={
                "tool_name": "validate_integration_boundary",
                "arguments": {
                    "systems": ["Payment Gateway", "Salesforce"],
                    "requires_pii": True,
                },
                "role": "architect",
            },
        )
        self.assertEqual(bnd.status_code, 200)
        self.assertEqual(bnd.json()["status"], "ok")
        self.assertEqual(bnd.json()["output"]["risk_tier"], "high")

    def test_mcp_permission_policy_denies_unknown_and_unauthorized_tools(self) -> None:
        unknown = self.client.post(
            "/api/v1/mcp/tools/call",
            json={
                "tool_name": "delete_cxone_tenant",
                "arguments": {},
                "role": "operator",
            },
        )
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(unknown.json()["status"], "denied")

        denied_role = self.client.post(
            "/api/v1/mcp/tools/call",
            json={
                "tool_name": "get_implementation_checklist",
                "arguments": {"phase": "design"},
                "role": "viewer",
            },
        )
        self.assertEqual(denied_role.status_code, 200)
        self.assertEqual(denied_role.json()["status"], "denied")

    def test_mcp_outage_falls_back_gracefully(self) -> None:
        res = self.client.post(
            "/api/v1/mcp/tools/call",
            headers={"X-Demo-Fault": "mcp"},
            json={
                "tool_name": "get_implementation_checklist",
                "arguments": {"phase": "all"},
                "role": "engineer",
            },
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "fallback")
        self.assertTrue(body["fallback_used"])
        self.assertGreaterEqual(len(body["output"]["items"]), 1)


if __name__ == "__main__":
    unittest.main()
