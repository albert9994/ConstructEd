"""100% deterministic grading engine: no network, no AI, same input => same score.

Free-text answers are graded in 3 layers:
  1. Structure  (20% of the points by default): minimum length + required elements.
  2. Concepts   (the remaining 80%): every concept has aliases; one hit is enough.
  3. Tone traps : banned expressions that cost points and raise a warning.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import Any

import snowballstemmer

_STEMMER = snowballstemmer.stemmer("english")

_CONTRACTIONS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bcan't\b"), "can not"),
    (re.compile(r"\bwon't\b"), "will not"),
    (re.compile(r"n't\b"), " not"),
    (re.compile(r"'m\b"), " am"),
    (re.compile(r"'re\b"), " are"),
    (re.compile(r"'ve\b"), " have"),
    (re.compile(r"'ll\b"), " will"),
    (re.compile(r"'d\b"), " would"),
    (re.compile(r"'s\b"), ""),
    (re.compile(r"\bcannot\b"), "can not"),
    (re.compile(r"\bcant\b"), "can not"),
    (re.compile(r"\bdont\b"), "do not"),
    (re.compile(r"\bdidnt\b"), "did not"),
    (re.compile(r"\bisnt\b"), "is not"),
    (re.compile(r"\be-mail"), "email"),
]

PASS_RATIO_FALLBACK = 0.6
START_WINDOW = 10
END_WINDOW = 12

_PATTERNS = {
    "number": re.compile(r"\d"),
    "time": re.compile(
        r"\b\d{1,2}[:.h]\d{2}\b|\b\d{1,2}\s?(?:am|pm)\b|\b(?:at|by|before)\s+\d{1,2}\b"
        r"|\b(?:in|within|under|maximum|max)\s+\d+\s*(?:min|hour|hr|day)"
    ),
}


def strip_diacritics(text: str) -> str:
    """"café" and "cafe" must grade the same."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize(text: str) -> str:
    """Lowercase, no accents, contractions expanded, no punctuation."""
    text = strip_diacritics(str(text or "").lower())
    text = text.replace("’", "'").replace("‘", "'").replace("`", "'")
    for pattern, replacement in _CONTRACTIONS:
        text = pattern.sub(replacement, text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def tokenize(text: str) -> list[str]:
    return normalize(text).split()


@lru_cache(maxsize=20000)
def stem(token: str) -> str:
    return _STEMMER.stemWord(token)


def _token_matches(word: str, target: str) -> bool:
    if word == target:
        return True
    # Very short words (no, hi, my) only match exactly.
    if len(word) <= 3 or len(target) <= 3:
        return False
    return stem(word) == stem(target)


def find_term(tokens: list[str], term: str, *, gap: int = 1) -> int:
    """Position of the first occurrence of the phrase (or -1). `gap` = filler words allowed."""
    target = tokenize(term)
    if not target:
        return -1
    for start in range(len(tokens)):
        if not _token_matches(tokens[start], target[0]):
            continue
        position = start
        for wanted in target[1:]:
            window = range(position + 1, min(position + 2 + gap, len(tokens)))
            position = next((i for i in window if _token_matches(tokens[i], wanted)), -1)
            if position == -1:
                break
        else:
            return start
    return -1


def _round(value: float) -> float:
    return round(value + 1e-9, 1)


def count_words(n: int) -> str:
    return f"{n} word" if n == 1 else f"{n} words"


def _min_words_check(min_words: int, word_count: int, passed: bool, is_author_view: bool) -> dict[str, Any]:
    subject = "The player wrote" if is_author_view else "You wrote"
    return {
        "label": f"At least {count_words(min_words)}",
        "passed": passed,
        "detail": f"{subject} {count_words(word_count)}.",
    }


def _enabled(items: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    return [item for item in (items or []) if item.get("enabled", True)]


def _check_structure_item(item: dict[str, Any], raw: str, tokens: list[str]) -> bool:
    position = item.get("position", "any")
    scope = tokens
    if position == "start":
        scope = tokens[:START_WINDOW]
    elif position == "end":
        scope = tokens[-END_WINDOW:]
    if any(find_term(scope, term) >= 0 for term in item.get("terms", [])):
        return True
    pattern = _PATTERNS.get(item.get("pattern") or "")
    return bool(pattern and pattern.search(strip_diacritics(raw.lower())))


def evaluate_free_text(answer: str, rubric: dict[str, Any], points: float) -> dict[str, Any]:
    raw = str(answer or "")
    tokens = tokenize(raw)
    word_count = len(tokens)

    # Layer 1: structure
    checks: list[dict[str, Any]] = []
    min_words = int(rubric.get("min_words") or 0)
    if min_words > 0:
        checks.append(_min_words_check(min_words, word_count, word_count >= min_words, False))
    for item in _enabled(rubric.get("required_structure")):
        passed = _check_structure_item(item, raw, tokens)
        checks.append({"label": item.get("label", "Required element"), "passed": passed, "detail": ""})

    concepts = _enabled(rubric.get("keywords_with_aliases"))
    structure_percent = float(rubric.get("structure_weight_percent", 20))
    if not checks:
        structure_percent = 0.0
    elif not concepts:
        structure_percent = 100.0
    structure_max = points * structure_percent / 100
    structure_score = structure_max * sum(c["passed"] for c in checks) / len(checks) if checks else 0.0
    if word_count == 0:
        structure_score = 0.0

    # Layer 2: concepts with aliases
    concept_pool = points - structure_max
    total_weight = sum(float(c.get("weight") or 1) for c in concepts) or 1.0
    matched: list[dict[str, Any]] = []
    missed: list[dict[str, Any]] = []
    concept_score = 0.0
    for concept in concepts:
        worth = concept_pool * float(concept.get("weight") or 1) / total_weight
        hit = next((t for t in concept.get("terms", []) if find_term(tokens, t) >= 0), None)
        entry = {"concept": concept.get("concept", "Concept"), "points": _round(worth)}
        if hit is None:
            missed.append({**entry, "examples": list(concept.get("terms", []))[:3]})
        else:
            concept_score += worth
            matched.append({**entry, "matched_term": hit})

    # Layer 3: tone traps (strict matching, so nobody is penalised by accident)
    traps: list[dict[str, Any]] = []
    for trap in _enabled(rubric.get("negative_keywords")):
        term = trap.get("term", "")
        if find_term(tokens, term, gap=0) >= 0:
            penalty = points * float(trap.get("penalty_percent", 15)) / 100
            warning = trap.get("warning") or f"“{term}” does not fit the register this message needs."
            traps.append({"term": term, "penalty": _round(penalty), "warning": warning})

    penalty_total = sum(t["penalty"] for t in traps)
    score = _round(max(0.0, min(float(points), structure_score + concept_score - penalty_total)))

    return {
        "type": "free_text",
        "score": score,
        "max_score": float(points),
        "word_count": word_count,
        "structure_check": {
            "score": _round(structure_score),
            "max": _round(structure_max),
            "checks": checks,
        },
        "concept_check": {"score": _round(concept_score), "max": _round(concept_pool if concepts else 0.0)},
        "matched_concepts": matched,
        "missed_concepts": missed,
        "tone_traps_triggered": traps,
        "human_readable_feedback": _summary(score, points, word_count, matched, missed, traps, checks),
    }


# (minimum ratio, message); the first threshold reached wins.
_BANDS = [
    (0.8, "Solid, well-structured response."),
    (0.5, "Right direction. A few details still need locking down."),
    (0.0, "Some elements landed, but essential ideas are missing."),
]
_NOTHING_YET = "Incomplete response: the key ideas in the brief are not there yet."


def _summary(score, points, word_count, matched, missed, traps, checks, is_author_view=False) -> str:
    if word_count == 0:
        if is_author_view:
            return "The player sent no text."
        return "Nothing was transmitted. Next time, send at least two sentences: every idea counts."
    ratio = score / points if points else 0
    parts = [_NOTHING_YET if score <= 0 else next(text for limit, text in _BANDS if ratio >= limit)]
    if matched:
        parts.append("Covered: " + ", ".join(m["concept"] for m in matched) + ".")
    if missed:
        parts.append("Missing: " + ", ".join(m["concept"] for m in missed) + ".")
    failed = [c["label"] for c in checks if not c["passed"]]
    if failed:
        parts.append("Structure gaps: " + "; ".join(failed) + ".")
    if traps:
        parts.append("Watch the tone: " + ", ".join(f"“{t['term']}”" for t in traps) + ".")
    return " ".join(parts)


def present_feedback(feedback: dict[str, Any], is_author_view: bool = False) -> dict[str, Any]:
    """Texts are rebuilt from the saved data at display time, so the point of view
    (player or facilitator) is always right."""
    if feedback.get("type") != "free_text":
        return dict(feedback)
    word_count = int(feedback.get("word_count") or 0)
    checks = []
    for check in feedback["structure_check"]["checks"]:
        minimum = re.search(r"\d+", check["label"]) if check.get("detail") else None
        if minimum:  # only the length check carries a detail line
            check = _min_words_check(int(minimum.group()), word_count, check["passed"], is_author_view)
        checks.append(check)
    concepts = feedback.get("concept_check") or {
        # results saved before the engine reported this layer
        "score": _round(sum(m["points"] for m in feedback["matched_concepts"])),
        "max": _round(feedback["max_score"] - feedback["structure_check"]["max"]),
    }
    return {
        **feedback,
        "concept_check": concepts,
        "structure_check": {**feedback["structure_check"], "checks": checks},
        "human_readable_feedback": _summary(
            feedback["score"],
            feedback["max_score"],
            word_count,
            feedback["matched_concepts"],
            feedback["missed_concepts"],
            feedback["tone_traps_triggered"],
            checks,
            is_author_view,
        ),
    }


def evaluate_objective(answer: str, correct_option_id: str, points: float, explanation: str) -> dict[str, Any]:
    """Multiple choice and True/False: exact comparison."""
    is_correct = str(answer).strip().upper() == str(correct_option_id).strip().upper()
    lead = "Correct call." if is_correct else "Wrong call."
    return {
        "type": "objective",
        "score": float(points) if is_correct else 0.0,
        "max_score": float(points),
        "is_correct": is_correct,
        "correct_option_id": correct_option_id,
        "human_readable_feedback": f"{lead} {explanation}".strip(),
    }


def evaluate(question: Any, answer: str, passing_percent: int | None = None) -> dict[str, Any]:
    """Single entry point for one question (an object with the attributes of models.Question)."""
    if question.q_type == "free_text":
        result = evaluate_free_text(answer, question.rubric_json or {}, question.points)
    else:
        result = evaluate_objective(
            answer, question.correct_option_id, question.points, question.explanation or ""
        )
    threshold = passing_percent / 100 if passing_percent is not None else PASS_RATIO_FALLBACK
    result["is_passed"] = (
        result["is_correct"]
        if result["type"] == "objective"
        else result["score"] >= result["max_score"] * threshold
    )
    return result
