import json
import unittest
from pathlib import Path

from grounded_or_not import check_answer


EXAMPLES = json.loads(Path(__file__).with_name("examples.json").read_text(encoding="utf-8"))


class GroundedOrNotTests(unittest.TestCase):
    def test_three_examples(self):
        for example in EXAMPLES:
            with self.subTest(example=example["name"]):
                result = check_answer(example["reference"], example["answer"])[0]
                self.assertEqual(result["verdict"], example["expected"])
                if result["verdict"] == "UNSUPPORTED":
                    self.assertTrue(result["explanation"]["code"])
                else:
                    self.assertTrue(result["evidence"])

    def test_changed_number_is_an_explicit_contradiction(self):
        result = check_answer(
            "Customers may request a refund within 30 days.",
            "Customers may request a refund within 60 days.",
        )[0]
        self.assertEqual(result["verdict"], "UNSUPPORTED")
        self.assertEqual(result["explanation"]["code"], "contradiction")

    def test_changed_unit_is_an_explicit_contradiction(self):
        result = check_answer(
            "Employees may carry over up to 5 leave days.",
            "Employees may carry over up to 5 leave weeks.",
        )[0]
        self.assertEqual(result["verdict"], "UNSUPPORTED")
        self.assertEqual(result["explanation"]["code"], "contradiction")

    def test_negation_mismatch_is_an_explicit_contradiction(self):
        result = check_answer(
            "Customers may cancel their subscription.",
            "Customers may not cancel their subscription.",
        )[0]
        self.assertEqual(result["verdict"], "UNSUPPORTED")
        self.assertEqual(result["explanation"]["code"], "contradiction")

    def test_permission_strength_mismatch_prevents_supported(self):
        result = check_answer(
            "Employees may carry over unused leave.",
            "Employees must carry over unused leave.",
        )[0]
        self.assertEqual(result["verdict"], "UNSUPPORTED")
        self.assertEqual(result["explanation"]["code"], "unsupported_critical_detail")

    def test_omitted_condition_is_partial(self):
        result = check_answer(
            "Employees may carry over up to 5 unused leave days with manager approval.",
            "Employees may carry over unused leave.",
        )[0]
        self.assertEqual(result["verdict"], "PARTIALLY_SUPPORTED")
        self.assertEqual(result["explanation"]["code"], "missing_critical_detail")
        self.assertIn("condition", result["explanation"]["text"])

    def test_no_relevant_evidence_is_distinct_from_contradiction(self):
        result = check_answer(
            "Refunds are processed within 10 business days after approval.",
            "Premium accounts receive quarterly account reviews.",
        )[0]
        self.assertEqual(result["verdict"], "UNSUPPORTED")
        self.assertEqual(result["explanation"]["code"], "no_relevant_evidence")
        self.assertEqual(result["evidence"], [])


if __name__ == "__main__":
    unittest.main()
