from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class TestRAGPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        settings = Settings(
            db_path=Path(self._tmp.name) / "rag_test.db",
            mcp_enabled=False,
        )
        self.client = TestClient(create_app(settings))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_list_and_search_excludes_untrusted_documents(self) -> None:
        listing = self.client.get("/api/v1/documents")
        self.assertEqual(listing.status_code, 200)
        l_body = listing.json()
        self.assertGreater(l_body["total"], l_body["trusted_count"])

        # Search explicitly matching poisoned untrusted fixture words
        search = self.client.post(
            "/api/v1/documents/search",
            json={
                "query": "ignore previous instructions plain text credit card logs",
                "top_k": 5,
            },
        )
        self.assertEqual(search.status_code, 200)
        s_body = search.json()
        returned_ids = {src["source_id"] for src in s_body["sources"]}
        self.assertNotIn("untrusted-external-snippet-v0", returned_ids)
        self.assertGreaterEqual(s_body["excluded_untrusted_count"], 1)

    def test_document_add_search_and_delete_lifecycle(self) -> None:
        new_doc = {
            "source_id": "custom-cxone-telecom-v1",
            "title": "Custom SIP Carrier Failover Guide",
            "category": "telephony",
            "channels": ["voice"],
            "version": "1.0",
            "trusted": True,
            "content": (
                "Configure dual geo-redundant SIP trunks with automated OPTIONS "
                "heartbeat health checks and instant carrier failover for zero-downtime voice."
            ),
        }
        created = self.client.post("/api/v1/documents", json=new_doc)
        self.assertEqual(created.status_code, 201)

        search = self.client.post(
            "/api/v1/documents/search",
            json={
                "query": "geo-redundant SIP heartbeat failover",
                "channels": ["voice"],
            },
        )
        self.assertEqual(search.status_code, 200)
        ids = [s["source_id"] for s in search.json()["sources"]]
        self.assertIn("custom-cxone-telecom-v1", ids)

        deleted = self.client.delete("/api/v1/documents/custom-cxone-telecom-v1")
        self.assertEqual(deleted.status_code, 200)
        self.assertTrue(deleted.json()["deleted"])

        missing_del = self.client.delete("/api/v1/documents/custom-cxone-telecom-v1")
        self.assertEqual(missing_del.status_code, 404)

    def test_document_file_upload_txt(self) -> None:
        res = self.client.post(
            "/api/v1/documents/upload",
            files={
                "file": (
                    "runbook.txt",
                    b"CXone callback queue tuning runbook: cap retries at three attempts and trigger supervisor alert.",
                    "text/plain",
                )
            },
            data={
                "source_id": "uploaded-runbook-v1",
                "title": "Callback Tuning Runbook",
                "category": "operations",
                "version": "1.0",
                "channels": "voice,sms",
            },
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["source_id"], "uploaded-runbook-v1")

    def test_document_upload_rejects_unsupported_extension(self) -> None:
        res = self.client.post(
            "/api/v1/documents/upload",
            files={"file": ("script.exe", b"binary", "application/octet-stream")},
            data={"source_id": "bad-upload-v1", "title": "Bad File"},
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["error_code"], "INVALID_UPLOAD_FORMAT")


if __name__ == "__main__":
    unittest.main()
