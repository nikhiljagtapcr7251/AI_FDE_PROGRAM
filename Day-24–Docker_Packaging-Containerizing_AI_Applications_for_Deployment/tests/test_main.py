import unittest

from pydantic import ValidationError

from app.main import PredictionRequest, analyze_text


class AnalyzeTextTests(unittest.TestCase):
    def test_positive_words_produce_a_positive_result(self) -> None:
        result = analyze_text("This is a great and useful demo")

        self.assertEqual(result.label, "positive")
        self.assertEqual(result.score, 2)
        self.assertEqual(result.matched_terms, ["great", "useful"])

    def test_negative_words_produce_a_negative_result(self) -> None:
        result = analyze_text("A poor and broken example")

        self.assertEqual(result.label, "negative")
        self.assertEqual(result.score, -2)

    def test_unknown_words_produce_a_neutral_result(self) -> None:
        result = analyze_text("Container packaging example")

        self.assertEqual(result.label, "neutral")
        self.assertEqual(result.score, 0)
        self.assertEqual(result.matched_terms, [])

    def test_request_rejects_empty_and_overlong_text(self) -> None:
        with self.assertRaises(ValidationError):
            PredictionRequest(text="")

        with self.assertRaises(ValidationError):
            PredictionRequest(text="x" * 2001)


if __name__ == "__main__":
    unittest.main()
