"""Missions as JSON files: export, strictly validated import and creation."""
from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from models import Mission, Question, Room
from schemas import MissionFile

FORMAT, VERSION = "constructed-mission", 1
MAX_FILE_BYTES = 512_000

# The interface renders everything as text (esc), so such markup would not run; it is still refused on
# import so a file from someone else cannot put it in the database. "<name@company.com>" passes.
_ACTIVE_MARKUP = re.compile(
    r"<\s*/?\s*(?:script|iframe|object|embed|svg|img|style|link|meta|form|base)\b|javascript:(?!\s)", re.IGNORECASE
)
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def check_text(value: Any, path: str = "") -> None:
    """Reject control characters and active markup in any text of the file."""
    if isinstance(value, dict):
        for key, item in value.items():
            check_text(item, f"{path} › {key}" if path else str(key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            check_text(item, f"{path} › {index}")
    elif isinstance(value, str):
        if _CONTROL.search(value):
            raise ValueError(f"{path}: the text contains control characters.")
        if _ACTIVE_MARKUP.search(value):
            raise ValueError(f"{path}: the text contains HTML or JavaScript, which is not allowed.")


# Pydantic error type -> plain explanation; the rest (e.g. our own rules) keep their message.
_PROBLEMS = {
    "json_invalid": "is not a valid JSON file",
    "model_type": "must be an object",
    "missing": "is missing",
    "extra_forbidden": "unknown field",
    "literal_error": "value not allowed",
    "string_type": "must be text",
    "int_type": "must be a whole number",
    "float_type": "must be a number",
    "bool_type": "must be true or false",
    "list_type": "must be a list",
    "string_too_long": "the text is too long",
    "string_too_short": "the text is too short or missing",
    "string_pattern_mismatch": "wrong format",
    "string_unicode": "contains invalid characters",
    "too_long": "has too many items",
    "too_short": "has too few items",
    "greater_than": "number out of range",
    "greater_than_equal": "number out of range",
    "less_than_equal": "number out of range",
}


def readable(error: ValidationError) -> str:
    """The first problems in a Pydantic error, in words an author understands."""
    lines = []
    for item in error.errors()[:4]:
        field = " › ".join(str(part) for part in item["loc"])
        message = _PROBLEMS.get(item["type"]) or str(item["msg"]).removeprefix("Value error, ")
        lines.append(f"{field}: {message}" if field else message)
    return "; ".join(lines)


def parse_file(raw: bytes) -> MissionFile:
    """Strict validation: exact types, no unknown fields, lengths and limits."""
    try:
        data = MissionFile.model_validate_json(raw, strict=True)
    except ValidationError as exc:
        raise ValueError(readable(exc)) from None
    check_text(data.model_dump())
    return data


def export_mission(mission: Mission) -> dict[str, Any]:
    return {
        "format": FORMAT,
        "version": VERSION,
        "mission": {
            "title": mission.title,
            "description": mission.description,
            "category": mission.category,
            "estimated_minutes": mission.estimated_minutes,
        },
        "rooms": [
            {
                "title": room.title,
                "narrative_story": room.narrative_story,
                "passing_score_percent": room.passing_score_percent,
                "hint_text": room.hint_text,
                "hint_detail": room.hint_detail,
                "scene_key": room.scene_key,
                "clues": room.clues_json or [],
                "chest": room.chest_puzzle_json or None,
                "questions": [
                    {
                        "q_type": q.q_type,
                        "prompt_text": q.prompt_text,
                        "points": q.points,
                        "options": q.options_json,
                        "correct_option_id": q.correct_option_id,
                        "rubric": q.rubric_json,
                        "explanation": q.explanation,
                        "competency": q.competency,
                    }
                    for q in room.questions
                ],
            }
            for room in mission.rooms
        ],
    }


def create_mission(db: Session, author_id: int, data: MissionFile) -> Mission:
    """Create an editable mission (never a template) from a validated file."""
    mission = Mission(author_id=author_id, **data.mission.model_dump())
    for room_index, spec in enumerate(data.rooms):
        columns = spec.columns()
        columns.pop("questions")
        room = Room(order_index=room_index, **columns)
        for index, q in enumerate(spec.questions):
            room.questions.append(
                Question(
                    order_index=index,
                    q_type=q.q_type,
                    prompt_text=q.prompt_text,
                    points=q.points,
                    options_json=[o.model_dump() for o in q.options] if q.options else None,
                    correct_option_id=q.correct_option_id,
                    rubric_json=q.rubric.model_dump() if q.rubric else None,
                    explanation=q.explanation,
                    competency=q.competency.strip(),
                )
            )
        mission.rooms.append(room)
    db.add(mission)
    db.commit()
    return mission
