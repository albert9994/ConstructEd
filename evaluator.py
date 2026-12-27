"""Motor de evaluare 100% determinist: fără rețea, fără AI, același input => același scor.

Răspunsuri libere, 3 straturi:
  1. Structură   (implicit 20% din punctaj): lungime minimă + elemente cerute.
  2. Concepte    (restul de 80%): fiecare concept are aliasuri; un singur alias găsit ajunge.
  3. Capcane     : expresii interzise care scad puncte și adaugă avertisment.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import Any

import snowballstemmer

_STEMMERS = {
    "en": snowballstemmer.stemmer("english"),
    "ro": snowballstemmer.stemmer("romanian"),
}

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
        r"\b\d{1,2}[:.h]\d{2}\b|\b\d{1,2}\s?(?:am|pm)\b|\bora\s+\d{1,2}\b"
        r"|\b(?:in|within|peste|maxim|maximum)\s+\d+\s*(?:de\s+)?(?:min|ore|ora|zile|hour|day)"
    ),
}


def strip_diacritics(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize(text: str) -> str:
    """lowercase + fără diacritice + contracții desfăcute + fără punctuație."""
    text = strip_diacritics(str(text or "").lower())
    text = text.replace("’", "'").replace("‘", "'").replace("`", "'")
    for pattern, replacement in _CONTRACTIONS:
        text = pattern.sub(replacement, text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def tokenize(text: str) -> list[str]:
    return normalize(text).split()


@lru_cache(maxsize=20000)
def stem(token: str, language: str) -> str:
    return _STEMMERS[language].stemWord(token)


def _token_matches(word: str, target: str, language: str, loose: bool) -> bool:
    if word == target:
        return True
    # Cuvintele foarte scurte (nu, va, hi, my) se potrivesc doar exact.
    if len(word) <= 3 or len(target) <= 3:
        return False
    a, b = stem(word, language), stem(target, language)
    if a == b:
        return True
    # Stemmerul românesc taie inegal ("verific" -> "verif", "verificare" -> "verific"),
    # așa că acceptăm și rădăcini care diferă prin cel mult 2 litere la final.
    if loose and language == "ro":
        short, long = sorted((a, b), key=len)
        return len(short) >= 5 and long.startswith(short) and len(long) - len(short) <= 2
    return False


def find_term(tokens: list[str], term: str, language: str, *, gap: int = 1, loose: bool = True) -> int:
    """Poziția primei apariții a expresiei (sau -1). `gap` = cuvinte de umplutură permise."""
    target = tokenize(term)
    if not target:
        return -1
    for start in range(len(tokens)):
        if not _token_matches(tokens[start], target[0], language, loose):
            continue
        position = start
        for wanted in target[1:]:
            window = range(position + 1, min(position + 2 + gap, len(tokens)))
            position = next(
                (i for i in window if _token_matches(tokens[i], wanted, language, loose)), -1
            )
            if position == -1:
                break
        else:
            return start
    return -1


def _round(value: float) -> float:
    return round(value + 1e-9, 1)


def _enabled(items: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    return [item for item in (items or []) if item.get("enabled", True)]


def _check_structure_item(item: dict[str, Any], raw: str, tokens: list[str], language: str) -> bool:
    position = item.get("position", "any")
    scope = tokens
    if position == "start":
        scope = tokens[:START_WINDOW]
    elif position == "end":
        scope = tokens[-END_WINDOW:]
    if any(find_term(scope, term, language) >= 0 for term in item.get("terms", [])):
        return True
    pattern = _PATTERNS.get(item.get("pattern") or "")
    return bool(pattern and pattern.search(strip_diacritics(raw.lower())))


def evaluate_free_text(answer: str, rubric: dict[str, Any], points: float) -> dict[str, Any]:
    language = rubric.get("language") if rubric.get("language") in _STEMMERS else "ro"
    raw = str(answer or "")
    tokens = tokenize(raw)
    word_count = len(tokens)

    # Strat 1: structură
    checks: list[dict[str, Any]] = []
    min_words = int(rubric.get("min_words") or 0)
    if min_words > 0:
        checks.append(
            {
                "label": f"Cel puțin {min_words} cuvinte",
                "passed": word_count >= min_words,
                "detail": f"Ai scris {word_count} cuvinte.",
            }
        )
    for item in _enabled(rubric.get("required_structure")):
        passed = _check_structure_item(item, raw, tokens, language)
        checks.append({"label": item.get("label", "Element cerut"), "passed": passed, "detail": ""})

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

    # Strat 2: concepte cu aliasuri
    concept_pool = points - structure_max
    total_weight = sum(float(c.get("weight") or 1) for c in concepts) or 1.0
    matched: list[dict[str, Any]] = []
    missed: list[dict[str, Any]] = []
    concept_score = 0.0
    for concept in concepts:
        worth = concept_pool * float(concept.get("weight") or 1) / total_weight
        hit = next((t for t in concept.get("terms", []) if find_term(tokens, t, language) >= 0), None)
        entry = {"concept": concept.get("concept", "Concept"), "points": _round(worth)}
        if hit is None:
            missed.append({**entry, "examples": list(concept.get("terms", []))[:3]})
        else:
            concept_score += worth
            matched.append({**entry, "matched_term": hit})

    # Strat 3: capcane de ton (potrivire strictă, ca să nu penalizăm din greșeală)
    traps: list[dict[str, Any]] = []
    for trap in _enabled(rubric.get("negative_keywords")):
        term = trap.get("term", "")
        if find_term(tokens, term, language, gap=0, loose=False) >= 0:
            penalty = points * float(trap.get("penalty_percent", 15)) / 100
            warning = trap.get("warning") or f"Expresia „{term}” nu se potrivește registrului cerut."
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
        "matched_concepts": matched,
        "missed_concepts": missed,
        "tone_traps_triggered": traps,
        "human_readable_feedback": _summary(score, points, word_count, matched, missed, traps, checks),
    }


def _summary(score, points, word_count, matched, missed, traps, checks) -> str:
    if word_count == 0:
        return "Nu ai trimis niciun text. Data viitoare scrie măcar două fraze: fiecare idee contează."
    ratio = score / points if points else 0
    parts = [
        "Răspuns foarte solid."
        if ratio >= 0.85
        else "Răspuns bun, mai sunt câteva detalii de adăugat."
        if ratio >= 0.6
        else "Un început bun. Uite ce poți întări."
    ]
    if matched:
        parts.append("Ai acoperit: " + ", ".join(m["concept"] for m in matched) + ".")
    if missed:
        parts.append("Lipsesc: " + ", ".join(m["concept"] for m in missed) + ".")
    failed = [c["label"] for c in checks if not c["passed"]]
    if failed:
        parts.append("La structură mai verifică: " + "; ".join(failed) + ".")
    if traps:
        parts.append("Atenție la ton: " + ", ".join(f"„{t['term']}”" for t in traps) + ".")
    return " ".join(parts)


def evaluate_objective(answer: str, correct_option_id: str, points: float, explanation: str) -> dict[str, Any]:
    """MCQ și Adevărat/Fals: comparație exactă."""
    is_correct = str(answer).strip().upper() == str(correct_option_id).strip().upper()
    lead = "Corect." if is_correct else "Nu e varianta corectă."
    return {
        "type": "objective",
        "score": float(points) if is_correct else 0.0,
        "max_score": float(points),
        "is_correct": is_correct,
        "correct_option_id": correct_option_id,
        "human_readable_feedback": f"{lead} {explanation}".strip(),
    }


def evaluate(question: Any, answer: str, passing_percent: int | None = None) -> dict[str, Any]:
    """Punct unic de intrare pentru o întrebare (obiect cu atributele din models.Question)."""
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
