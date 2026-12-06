"""A small, deterministic checker for claims against a reference text."""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path


_WORD_RE = re.compile(r"[\w]+(?:['’][\w]+)?", re.UNICODE)
_NUMBER_RE = re.compile(r"(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?(?![\w.])")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|;\s*")

_STOP_WORDS = {
    "a", "an", "and", "any", "are", "as", "at", "be", "been", "being",
    "but", "by", "for", "from", "had", "has", "have", "he", "her", "hers",
    "him", "his", "i", "if", "in", "into", "is", "it", "its", "me", "my",
    "of", "on", "or", "our", "ours", "she", "so", "that", "the", "their",
    "them", "then", "there", "these", "they", "this", "those", "to", "was",
    "we", "were", "what", "when", "where", "which", "who", "will", "with",
    "you", "your", "yours", "over", "up", "within", "after", "before", "upon",
    "unless", "provided", "only", "subject", "may", "can", "could", "must",
    "shall", "should", "would", "might", "will", "not", "no", "never", "without",
    "cannot", "cant", "dont", "doesnt", "didnt", "isnt", "arent", "wasnt", "werent",
    "wont", "wouldnt", "shouldnt", "couldnt", "mustnt", "allowed", "permitted",
    "prohibited", "forbidden", "required", "eligible", "entitled", "need", "needs",
    "to", "have", "has", "had",
}

_UNIT_CANONICAL = {
    "day": "day", "days": "day", "week": "week", "weeks": "week",
    "month": "month", "months": "month", "year": "year", "years": "year",
    "hour": "hour", "hours": "hour", "minute": "minute", "minutes": "minute",
    "second": "second", "seconds": "second", "dollar": "dollar", "dollars": "dollar",
    "percent": "percent", "percentage": "percent", "mile": "mile", "miles": "mile",
    "kilometer": "kilometer", "kilometers": "kilometer", "km": "kilometer",
    "kg": "kilogram", "kilogram": "kilogram", "kilograms": "kilogram",
    "lb": "pound", "lbs": "pound", "pound": "pound", "pounds": "pound",
}

_NEGATION_RE = re.compile(
    r"\b(?:not|never|without|neither|nor|cannot|can't|cant|don't|dont|doesn't|doesnt|"
    r"didn't|didnt|isn't|isnt|aren't|arent|wasn't|wasnt|weren't|werent|won't|wont|"
    r"wouldn't|wouldnt|shouldn't|shouldnt|couldn't|couldnt|mustn't|mustnt)\b|"
    r"\bno\b(?!\s+(?:more|less|fewer|later|earlier)\b)",
    re.IGNORECASE,
)
_PROHIBITED_RE = re.compile(
    r"\b(?:may|must|can|could|shall|will|should)\s+not\b|\bcannot\b|\bcan't\b|"
    r"\bcant\b|\bprohibited\b|\bforbidden\b|\bdisallowed\b|\bnot\s+allowed\b",
    re.IGNORECASE,
)
_OBLIGATORY_RE = re.compile(
    r"\b(?:must|shall|required|need\s+to|needs\s+to|have\s+to|has\s+to)\b",
    re.IGNORECASE,
)
_PERMISSIVE_RE = re.compile(
    r"\b(?:may|can|could|allowed|permitted|eligible|entitled)\b", re.IGNORECASE
)

_CONDITION_RE = re.compile(
    r"\b(?P<cue>only\s+if|if|unless|provided\s+that|subject\s+to|after|before|"
    r"within|upon)\b\s*(?P<body>[^,.;]*)|"
    r"\b(?P<approval_cue>with|without)\s+(?P<approval_body>(?:[\w'-]+\s+){0,3}approval)\b|"
    r"\b(?P<approval_body2>(?:manager|supervisor|prior|written)\s+approval)\b",
    re.IGNORECASE,
)
_CONDITION_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "if", "in",
    "is", "it", "of", "on", "or", "the", "then", "to", "when", "with", "without",
    "only", "unless", "provided", "that", "subject", "after", "before", "within", "upon",
}


def _normalize_word(word: str) -> str:
    word = word.lower().replace("’", "'")
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("s") and len(word) > 3 and not word.endswith("ss"):
        return word[:-1]
    return word


def _content_tokens(text: str) -> set[str]:
    tokens: set[str] = set()
    for match in _WORD_RE.finditer(text.lower().replace("’", "'")):
        token = _normalize_word(match.group())
        if token.isdigit() or any(char.isdigit() for char in token):
            continue
        if token in _STOP_WORDS or token in _UNIT_CANONICAL:
            continue
        tokens.add(token)
    return tokens


def _split_sentences(text: str) -> list[str]:
    sentences: list[str] = []
    for line in text.splitlines():
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", line).strip()
        if not line:
            continue
        for part in _SENTENCE_RE.split(line):
            part = part.strip(" \t\r\n-•")
            if part:
                sentences.append(part)
    return sentences


def _claim_sentences(answer: str) -> list[str]:
    return _split_sentences(answer)


def _evidence_for_claim(claim: str, reference_sentences: list[str]) -> tuple[list[dict], float]:
    claim_tokens = _content_tokens(claim)
    if not claim_tokens:
        return [], 0.0

    candidates = []
    for sentence in reference_sentences:
        sentence_tokens = _content_tokens(sentence)
        common = claim_tokens & sentence_tokens
        coverage = len(common) / len(claim_tokens)
        minimum_overlap = 1 if len(claim_tokens) == 1 else 2
        # Relevance is only a retrieval step. It does not itself mean the claim is true.
        if len(common) >= minimum_overlap and coverage >= 0.25:
            candidates.append((coverage, len(common), sentence, common))

    candidates.sort(key=lambda item: (item[0], item[1], -len(item[2])), reverse=True)
    if not candidates:
        return [], 0.0

    selected = []
    covered: set[str] = set()
    for coverage, common_count, sentence, common in candidates:
        if common <= covered:
            continue
        selected.append({"text": sentence, "relevance": round(coverage, 3)})
        covered.update(common)
        if len(selected) == 3 or covered == claim_tokens:
            break
    return selected, len(covered) / len(claim_tokens)


def _numbers(text: str) -> list[tuple[Decimal, str | None]]:
    words = list(_WORD_RE.finditer(text.lower().replace("’", "'")))
    number_matches = list(_NUMBER_RE.finditer(text))
    result: list[tuple[Decimal, str | None]] = []
    for number_match in number_matches:
        try:
            value = Decimal(number_match.group().replace(",", ""))
        except InvalidOperation:
            continue
        if text[max(0, number_match.start() - 1):number_match.start()] == "$":
            result.append((value, "dollar"))
            continue
        nearby = []
        for word_match in words:
            raw = word_match.group().lower().replace("’", "'")
            canonical = _UNIT_CANONICAL.get(raw)
            if canonical is None:
                continue
            distance = min(abs(word_match.start() - number_match.end()), abs(number_match.start() - word_match.end()))
            if distance <= 32:
                nearby.append((distance, canonical))
        unit = min(nearby)[1] if nearby else None
        if re.match(r"\s*%", text[number_match.end():]):
            unit = "percent"
        result.append((value, unit))
    return result


def _permission(text: str) -> str | None:
    if _PROHIBITED_RE.search(text):
        return "prohibited"
    if _OBLIGATORY_RE.search(text):
        return "obligatory"
    if _PERMISSIVE_RE.search(text):
        return "permissive"
    return None


def _conditions(text: str) -> list[tuple[str, frozenset[str]]]:
    found = []
    for match in _CONDITION_RE.finditer(text):
        if match.group("cue"):
            cue = "unless" if match.group("cue").lower().startswith("unless") else match.group("cue").lower()
            body = match.group("body") or ""
        elif match.group("approval_cue"):
            cue = "negative_requirement" if match.group("approval_cue").lower() == "without" else "requirement"
            body = match.group("approval_body") or ""
        else:
            cue = "requirement"
            body = match.group("approval_body2") or ""
        terms = frozenset(
            _normalize_word(word)
            for word in _WORD_RE.findall(body.lower())
            if _normalize_word(word) not in _CONDITION_STOP_WORDS
        )
        found.append((cue, terms))
    return found


def _critical_review(claim: str, evidence_text: str) -> tuple[list[str], list[str], list[str]]:
    contradictions: list[str] = []
    missing: list[str] = []
    unsupported: list[str] = []

    reference_numbers = _numbers(evidence_text)
    answer_numbers = _numbers(claim)
    if reference_numbers and not answer_numbers:
        missing.append("the reference's numerical limit or quantity")
    elif answer_numbers and not reference_numbers:
        unsupported.append("a numerical detail absent from the reference")
    elif reference_numbers and answer_numbers:
        ref_values = [value for value, _ in reference_numbers]
        ans_values = [value for value, _ in answer_numbers]
        if ref_values != ans_values:
            contradictions.append("the numerical value differs from the reference")
        else:
            ref_units = [unit for _, unit in reference_numbers]
            ans_units = [unit for _, unit in answer_numbers]
            for ref_unit, ans_unit in zip(ref_units, ans_units):
                if ref_unit and not ans_unit:
                    missing.append(f"the unit '{ref_unit}'")
                elif ans_unit and not ref_unit:
                    unsupported.append(f"the unit '{ans_unit}'")
                elif ref_unit != ans_unit:
                    contradictions.append("the measurement unit differs from the reference")

    ref_negated = bool(_NEGATION_RE.search(evidence_text))
    answer_negated = bool(_NEGATION_RE.search(claim))
    if ref_negated != answer_negated:
        contradictions.append("the answer reverses the reference's negation")

    ref_permission = _permission(evidence_text)
    answer_permission = _permission(claim)
    if ref_permission and not answer_permission:
        missing.append(f"the reference's {ref_permission} permission level")
    elif answer_permission and not ref_permission:
        unsupported.append("a permission level the reference does not state")
    elif ref_permission and answer_permission and ref_permission != answer_permission:
        if {ref_permission, answer_permission} == {"prohibited", "permissive"}:
            contradictions.append("the answer reverses whether the action is allowed")
        else:
            unsupported.append("a permission level that differs from the reference")

    ref_conditions = _conditions(evidence_text)
    answer_conditions = _conditions(claim)
    if ref_conditions and not answer_conditions:
        missing.append("a condition stated in the reference")
    elif answer_conditions and not ref_conditions:
        unsupported.append("a condition not stated in the reference")
    elif ref_conditions and answer_conditions and ref_conditions != answer_conditions:
        ref_by_terms = {terms: cue for cue, terms in ref_conditions}
        answer_by_terms = {terms: cue for cue, terms in answer_conditions}
        common_terms = set(ref_by_terms) & set(answer_by_terms)
        opposite = any(
            {ref_by_terms[terms], answer_by_terms[terms]} == {"requirement", "negative_requirement"}
            for terms in common_terms
        )
        if opposite:
            contradictions.append("the answer reverses a stated condition")
        else:
            unsupported.append("a condition that differs from the reference")

    return contradictions, missing, unsupported


def _result_for_claim(claim: str, reference_sentences: list[str]) -> dict:
    evidence, coverage = _evidence_for_claim(claim, reference_sentences)
    if not evidence:
        return {
            "claim": claim,
            "verdict": "UNSUPPORTED",
            "evidence": [],
            "explanation": {
                "code": "no_relevant_evidence",
                "text": "No reference sentence has enough shared content to count as relevant evidence.",
            },
        }

    evidence_text = " ".join(item["text"] for item in evidence)
    contradictions, missing, unsupported = _critical_review(claim, evidence_text)
    if contradictions:
        return {
            "claim": claim,
            "verdict": "UNSUPPORTED",
            "evidence": evidence,
            "explanation": {"code": "contradiction", "text": "; ".join(contradictions) + "."},
        }
    if unsupported:
        return {
            "claim": claim,
            "verdict": "UNSUPPORTED",
            "evidence": evidence,
            "explanation": {
                "code": "unsupported_critical_detail",
                "text": "The answer adds or changes a critical detail: " + "; ".join(unsupported) + ".",
            },
        }
    if missing:
        return {
            "claim": claim,
            "verdict": "PARTIALLY_SUPPORTED",
            "evidence": evidence,
            "explanation": {
                "code": "missing_critical_detail",
                "text": "The answer omits " + "; ".join(missing) + ".",
            },
        }
    if coverage >= 0.80:
        verdict = "SUPPORTED"
        code = "supported_by_reference"
        explanation = "Relevant reference evidence covers the claim, with no detected critical-detail mismatch."
    elif coverage >= 0.35:
        verdict = "PARTIALLY_SUPPORTED"
        code = "partial_content_coverage"
        explanation = "The reference supports some of the claim's content, but not all of it."
    else:
        verdict = "UNSUPPORTED"
        code = "insufficient_content_coverage"
        explanation = "The closest relevant evidence covers too little of the claim to support it."
    return {
        "claim": claim,
        "verdict": verdict,
        "evidence": evidence,
        "explanation": {"code": code, "text": explanation},
    }


def check_answer(reference_text: str, answer_text: str) -> list[dict]:
    """Return one verdict, evidence list, and explanation for each answer claim."""
    reference_sentences = _split_sentences(reference_text)
    claims = _claim_sentences(answer_text)
    return [_result_for_claim(claim, reference_sentences) for claim in claims]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check answer claims against a reference document.")
    parser.add_argument("--reference", required=True, type=Path, help="Path to the reference text file")
    parser.add_argument("--answer", required=True, type=Path, help="Path to the AI answer text file")
    args = parser.parse_args(argv)
    try:
        reference_text = args.reference.read_text(encoding="utf-8")
        answer_text = args.answer.read_text(encoding="utf-8")
    except OSError as exc:
        parser.error(str(exc))
    json.dump({"claims": check_answer(reference_text, answer_text)}, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
