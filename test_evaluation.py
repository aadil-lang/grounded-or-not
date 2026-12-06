import io
import unittest

from evaluate import evaluate_cases, load_dataset, report_results


class EvaluationTests(unittest.TestCase):
    def test_all_dataset_cases_load_with_unique_ids(self):
        policy, cases = load_dataset()
        self.assertTrue(policy.strip())
        self.assertEqual(len(cases), 10)
        ids = [case["id"] for case in cases]
        self.assertEqual(len(ids), len(set(ids)))

    def test_every_case_produces_verdicts_and_dataset_expectations_match(self):
        policy, cases = load_dataset()
        results = evaluate_cases(policy, cases)
        self.assertEqual(len(results), len(cases))
        for case, result in zip(cases, results):
            with self.subTest(case=case["id"]):
                self.assertEqual(len(result["actual_verdicts"]), len(case["expected_verdicts"]))
                self.assertTrue(result["passed"], msg=f"{case['id']}: {result['actual_verdicts']}")

    def test_expected_and_actual_verdicts_are_compared(self):
        policy, cases = load_dataset()
        supported = cases[0]
        matching = evaluate_cases(policy, [supported])[0]
        self.assertTrue(matching["passed"])

        incorrect_expectation = {**supported, "expected_verdicts": ["UNSUPPORTED"]}
        mismatching = evaluate_cases(policy, [incorrect_expectation])[0]
        self.assertFalse(mismatching["passed"])
        self.assertEqual(mismatching["actual_verdicts"], ["SUPPORTED"])

    def test_report_counts_and_identifies_failures(self):
        policy, cases = load_dataset()
        passing_case = cases[0]
        failing_case = {**cases[0], "id": "DELIBERATE-FAIL", "expected_verdicts": ["UNSUPPORTED"]}
        results = evaluate_cases(policy, [passing_case, failing_case])
        output = io.StringIO()

        summary = report_results(results, output)
        report = output.getvalue()
        self.assertEqual(summary["total_cases"], 2)
        self.assertEqual(summary["passed_cases"], 1)
        self.assertEqual(summary["failed_cases"], 1)
        self.assertEqual(summary["accuracy"], 0.5)
        self.assertEqual(summary["failed_case_ids"], ["DELIBERATE-FAIL"])
        self.assertIn("FAIL DELIBERATE-FAIL", report)
        self.assertIn("Expected: ['UNSUPPORTED']", report)
        self.assertIn("Actual:   ['SUPPORTED']", report)


if __name__ == "__main__":
    unittest.main()
