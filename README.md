# Grounded or Not

A small, dependency free Python CLI that checks answer claims against a reference text. It uses transparent text matching and critical-detail checks; it does not call an LLM or an external service.

## Run it

Use Python 3.12. Save the policy and answer as UTF-8 text files, then run:

```powershell
python grounded_or_not.py --reference policy.txt --answer answer.txt
```

The command prints JSON with one object per sentence or bullet in the answer. Each object contains the claim, verdict, reference evidence snippets, and an explanation code and message. `no_relevant_evidence` means no useful reference sentence was found; `contradiction` means relevant evidence explicitly conflicts with a critical detail in the answer.

The same check is available to Python callers:

```python
from grounded_or_not import check_answer

results = check_answer(reference_text, answer_text)
```

## Verdict rules

- Evidence relevance uses overlap between informative words to find candidate reference sentences. Overlap alone never produces a supported verdict.
- The checker separately compares numeric values and common units, negation, permission level, and recognized conditions. A changed value or reversed polarity is reported as a contradiction. A critical qualifier present in the reference but omitted by the answer makes the claim partially supported.
- With no critical-detail issue, high content coverage is `SUPPORTED`, some coverage is `PARTIALLY_SUPPORTED`, and too little coverage is `UNSUPPORTED`.

`examples.json` contains the three hand-written examples. Run their checks and the focused edge-case tests with:

```powershell
python -m unittest -v
```

## Limitations and one thing to change

This is a heuristic, not a natural-language reasoner. Sentence splitting, word overlap, units, permission phrases, and condition detection handle common simple English forms; paraphrases, complex clauses, pronouns, scope, and unusual wording can be missed. The evidence snippet may be topically relevant without proving the full statement, which is why the checker also uses coverage and critical-detail checks.

The first thing to improve would be a broader, reviewed set of policy examples for tuning the evidence threshold and critical-detail patterns without losing the tool's explainability.
