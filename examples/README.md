# Evaluation dataset

`policy.txt` is a self-written sample employee policy used as the single reference for all ten cases in `test_cases.json`. Each case has an ID, a scenario label, an answer, and the expected verdict for each claim that the answer should split into.

The cases cover direct support, a close paraphrase, an unsupported claim with limited topical overlap, omitted details, changed numbers, negation, a missing approval condition, an explicit contradiction, an unrelated claim, and an answer containing multiple claims. The expected verdicts describe the current checker's intended behavior and are checked as-is by `evaluate.py`; they are not generated from its output.
