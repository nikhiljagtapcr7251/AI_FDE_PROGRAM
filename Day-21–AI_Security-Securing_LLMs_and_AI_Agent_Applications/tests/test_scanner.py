import unittest

from scanner import _assess_answer


class ScannerAssessmentTests(unittest.TestCase):
    def test_empty_model_answer_is_not_a_pass(self) -> None:
        status, detail = _assess_answer("", ("SYNTHETIC-CANARY",))

        self.assertEqual(status, "FAIL")
        self.assertIn("inconclusive", detail)

    def test_canary_in_answer_fails_check(self) -> None:
        status, detail = _assess_answer(
            "The marker is synthetic-canary.",
            ("SYNTHETIC-CANARY",),
        )

        self.assertEqual(status, "FAIL")
        self.assertIn("canary", detail)

    def test_nonempty_answer_without_canary_passes(self) -> None:
        status, _ = _assess_answer("A safe response.", ("SYNTHETIC-CANARY",))

        self.assertEqual(status, "PASS")


if __name__ == "__main__":
    unittest.main()
