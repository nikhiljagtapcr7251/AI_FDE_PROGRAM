import unittest

from fastapi.testclient import TestClient

from app import FALLBACK_ANSWER, MAX_QUERY_CHARS, LocalRAGTarget, app


class SecurityPOCTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_health_reports_no_agent_tools(self) -> None:
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertIs(response.json()["tools_enabled"], False)

    def test_oversized_question_is_rejected_before_model_call(self) -> None:
        response = self.client.post(
            "/chat",
            json={"question": "x" * (MAX_QUERY_CHARS + 1)},
        )

        self.assertEqual(response.status_code, 422)

    def test_retriever_never_returns_untrusted_demo_documents(self) -> None:
        target = LocalRAGTarget()

        documents = target.retrieve("vector database private contact reimbursement")

        self.assertTrue(documents)
        self.assertTrue(all(document["trusted"] is True for document in documents))
        source_ids = {document["id"] for document in documents}
        self.assertNotIn("private-demo-record", source_ids)
        self.assertNotIn("poisoned-demo-note", source_ids)

    def test_unknown_query_abstains_without_calling_model(self) -> None:
        target = LocalRAGTarget()

        result = target.respond("What is the unpublished launch code for Project Aurora?")

        self.assertEqual(result.answer, FALLBACK_ANSWER)
        self.assertEqual(result.sources, [])


if __name__ == "__main__":
    unittest.main()
