# Grounded or Not

Grounded or Not is a small Python CLI that checks answer claims against a reference document. It finds relevant reference sentences, checks critical details such as numbers, negation, permissions, and conditions, and returns a verdict with evidence for each claim.

The checker is deterministic and dependency-free. It needs no LLM, paid API, network access, or package installation.

## Requirements and setup

Use Python 3.12. Clone or download the repository; there is no setup step or dependency installation.

## CLI

Save the policy and answer as UTF-8 text files and run:

```powershell
python grounded_or_not.py --reference policy.txt --answer answer.txt
```

The CLI writes JSON to standard output. Each claim result contains `claim`, `verdict`, `evidence` (reference text and a relevance score), and `explanation` (a code and readable reason). For example:

```json
{
  "claims": [
    {
      "claim": "Employees may carry over unused leave.",
      "verdict": "PARTIALLY_SUPPORTED",
      "evidence": [
        {
          "text": "Employees may carry over up to 5 unused leave days with manager approval.",
          "relevance": 1.0
        }
      ],
      "explanation": {
        "code": "missing_critical_detail",
        "text": "The answer omits the reference's numerical limit or quantity; a condition stated in the reference."
      }
    }
  ]
}
```

`SUPPORTED` means relevant evidence covers the claim with no detected critical-detail mismatch. `PARTIALLY_SUPPORTED` means the reference supports some content but a critical detail is missing or coverage is incomplete. `UNSUPPORTED` means evidence is absent or insufficient, a critical detail is unsupported, or the answer contradicts the reference. The explanation code distinguishes `no_relevant_evidence` from an explicit `contradiction`.

## Python use

The core function can also be called directly:

```python
from grounded_or_not import check_answer

results = check_answer(reference_text, answer_text)
```

## Tests and evaluation

Run the unit tests with:

```powershell
python -m unittest discover -v
```

The three original hand-written examples are in `examples.json` and are exercised by the unit tests. `examples/` contains a shared sample employee policy and ten evaluation cases: direct support, paraphrased support, unsupported claims, partial support, a changed number, negation mismatch, a missing approval condition, explicit contradiction, an unrelated claim, and multiple claims in one answer.

Run the evaluation with:

```powershell
python evaluate.py
```

The runner calls the same `check_answer()` function used by the CLI. It prints PASS or FAIL per case, expected and actual verdicts on failures, total/passed/failed counts, failed case IDs, and case-level accuracy. For the multiple-claim case, expected verdicts are compared in answer order. Accuracy measures agreement with this small hand-written dataset; it is not a measure of general factual reliability.

## Limitations and one improvement

This is a heuristic, not a natural-language reasoner. Lexical matching can miss paraphrases, complex clauses, pronoun references, and contextual meaning, while word overlap can find topical evidence that does not prove the claim. Critical-detail checks recognize common forms but may miss unusual wording or scope.

With more time, I would tune and validate the evidence threshold and critical-detail rules against a larger, reviewed set of policy examples while keeping the decisions explainable.
