"""Run the checked-in evaluation cases through the claim checker."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TextIO

from grounded_or_not import check_answer


DATASET_DIR = Path(__file__).parent / "examples"
VALID_VERDICTS = {"SUPPORTED", "PARTIALLY_SUPPORTED", "UNSUPPORTED"}


def load_dataset(dataset_dir: Path = DATASET_DIR) -> tuple[str, list[dict]]:
    """Read the shared reference policy and its evaluation cases."""
    policy = (dataset_dir / "policy.txt").read_text(encoding="utf-8")
    cases = json.loads((dataset_dir / "test_cases.json").read_text(encoding="utf-8"))
    if not isinstance(cases, list):
        raise ValueError("test_cases.json must contain a JSON list")

    seen_ids: set[str] = set()
    for case in cases:
        required = {"id", "scenario", "answer", "expected_verdicts"}
        if not isinstance(case, dict) or not required <= case.keys():
            raise ValueError("Each evaluation case must include id, scenario, answer, and expected_verdicts")
        if case["id"] in seen_ids:
            raise ValueError(f"Duplicate evaluation case ID: {case['id']}")
        seen_ids.add(case["id"])
        expected = case["expected_verdicts"]
        if not isinstance(expected, list) or not expected or any(v not in VALID_VERDICTS for v in expected):
            raise ValueError(f"Invalid expected_verdicts for {case['id']}")
    return policy, cases


def evaluate_cases(reference_text: str, cases: list[dict]) -> list[dict]:
    """Run each case through check_answer and compare per-claim verdicts."""
    results = []
    for case in cases:
        claim_results = check_answer(reference_text, case["answer"])
        actual = [result["verdict"] for result in claim_results]
        expected = case["expected_verdicts"]
        results.append({
            "id": case["id"],
            "scenario": case["scenario"],
            "expected_verdicts": expected,
            "actual_verdicts": actual,
            "passed": actual == expected,
            "claims": claim_results,
        })
    return results


def report_results(results: list[dict], output: TextIO = sys.stdout) -> dict:
    """Print case-level outcomes and return case-level summary counts."""
    failed_ids = []
    passed = 0
    for result in results:
        label = "PASS" if result["passed"] else "FAIL"
        print(f"{label} {result['id']}: {result['scenario']}", file=output)
        if result["passed"]:
            passed += 1
        else:
            failed_ids.append(result["id"])
            print(f"  Expected: {result['expected_verdicts']}", file=output)
            print(f"  Actual:   {result['actual_verdicts']}", file=output)

    total = len(results)
    failed = total - passed
    accuracy = passed / total if total else 0.0
    print(f"Total cases: {total}", file=output)
    print(f"Passed cases: {passed}", file=output)
    print(f"Failed cases: {failed}", file=output)
    print(f"Accuracy: {accuracy:.1%}", file=output)
    print(f"Failed case IDs: {', '.join(failed_ids) if failed_ids else 'none'}", file=output)
    return {
        "total_cases": total,
        "passed_cases": passed,
        "failed_cases": failed,
        "accuracy": accuracy,
        "failed_case_ids": failed_ids,
    }


def main() -> int:
    policy, cases = load_dataset()
    results = evaluate_cases(policy, cases)
    summary = report_results(results)
    return 1 if summary["failed_cases"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
