import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient

import upload
from main import app


class ChunkTextTests(unittest.TestCase):
    def test_chunks_overlap_without_losing_text(self) -> None:
        self.assertEqual(
            upload.chunk_text("abcdefghijk", chunk_size=6, chunk_overlap=2),
            ["abcdef", "efghij", "ijk"],
        )

    def test_invalid_overlap_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            upload.chunk_text("text", chunk_size=4, chunk_overlap=4)


class EmbeddingErrorTests(unittest.TestCase):
    def test_provider_failure_is_logged_without_leaking_details_to_response(self) -> None:
        fake_ollama = Mock()
        fake_ollama.embed.side_effect = httpx.ConnectError("sample provider error")

        with patch.object(upload, "_get_ollama_client", return_value=fake_ollama):
            with self.assertLogs("upload", level="ERROR") as captured:
                with self.assertRaises(HTTPException) as raised:
                    upload._create_embeddings(["sample text"])

        self.assertIn("sample provider error", "\n".join(captured.output))
        self.assertNotIn("sample provider error", raised.exception.detail)


class QueryEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_query_returns_answer_and_source_metadata(self) -> None:
        fake_ollama = Mock()
        fake_ollama.embed.return_value.embeddings = [[0.1, 0.2]]
        fake_ollama.chat.return_value.message.content = "The answer is in the PDF."

        fake_collection = Mock()
        fake_collection.count.return_value = 1
        fake_collection.query.return_value = {
            "documents": [["Relevant document text"]],
            "metadatas": [[{"source": "guide.pdf", "chunk_index": 2}]],
            "distances": [[0.15]],
        }

        with (
            patch.object(upload, "_get_ollama_client", return_value=fake_ollama),
            patch.object(upload, "collection", fake_collection),
        ):
            response = self.client.post("/query", json={"question": "What is the answer?"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["answer"], "The answer is in the PDF.")
        self.assertEqual(response.json()["sources"][0]["filename"], "guide.pdf")
        self.assertEqual(response.json()["sources"][0]["chunk_index"], 2)

    def test_upload_indexes_pdf_chunks(self) -> None:
        fake_collection = Mock()
        with (
            TemporaryDirectory() as upload_dir,
            patch.object(upload, "UPLOAD_DIR", Path(upload_dir)),
            patch.object(upload, "_extract_pdf_text", return_value="Text from the PDF."),
            patch.object(upload, "_create_embeddings", return_value=[[0.1, 0.2]]),
            patch.object(upload, "collection", fake_collection),
        ):
            response = self.client.post(
                "/upload",
                files={"file": ("guide.pdf", b"%PDF test content", "application/pdf")},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["chunks_added"], 1)
        self.assertEqual(fake_collection.add.call_args.kwargs["documents"], ["Text from the PDF."])
        self.assertEqual(fake_collection.add.call_args.kwargs["metadatas"][0]["source"], "guide.pdf")

    def test_query_without_documents_does_not_call_ollama(self) -> None:
        fake_collection = Mock()
        fake_collection.count.return_value = 0

        with (
            patch.object(upload, "_get_ollama_client") as ollama_client,
            patch.object(upload, "collection", fake_collection),
        ):
            response = self.client.post("/query", json={"question": "Anything in the files?"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sources"], [])
        ollama_client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
