"""Misiuni ca fișiere JSON: export, import validat strict și creare în bază."""
from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from models import Mission, Question, Room
from schemas import MissionFile

FORMAT, VERSION = "constructed-mission", 1
MAX_FILE_BYTES = 512_000

# Interfața afișează totul ca text (esc), deci astfel de marcaje n-ar rula; le refuzăm totuși la import,
# ca un fișier primit de la altcineva să nu aducă așa ceva în bază. Adresele „<nume@firma.ro>” trec.
_ACTIVE_MARKUP = re.compile(
    r"<\s*/?\s*(?:script|iframe|object|embed|svg|img|style|link|meta|form|base)\b|javascript:(?!\s)", re.IGNORECASE
)
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def check_text(value: Any, path: str = "") -> None:
    """Refuză caracterele de control și marcajele active din orice text al fișierului."""
    if isinstance(value, dict):
        for key, item in value.items():
            check_text(item, f"{path} › {key}" if path else str(key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            check_text(item, f"{path} › {index}")
    elif isinstance(value, str):
        if _CONTROL.search(value):
            raise ValueError(f"{path}: textul conține caractere de control.")
        if _ACTIVE_MARKUP.search(value):
            raise ValueError(f"{path}: textul conține cod HTML sau JavaScript, care nu este permis.")


# Tipul erorii Pydantic -> explicație în română; restul (ex. regulile proprii) își păstrează mesajul.
_PROBLEMS = {
    "json_invalid": "nu este un fișier JSON valid",
    "model_type": "trebuie să fie un obiect",
    "missing": "lipsește",
    "extra_forbidden": "câmp necunoscut",
    "literal_error": "valoare nepermisă",
    "string_type": "trebuie să fie text",
    "int_type": "trebuie să fie număr întreg",
    "float_type": "trebuie să fie număr",
    "bool_type": "trebuie să fie true sau false",
    "list_type": "trebuie să fie listă",
    "string_too_long": "textul este prea lung",
    "string_too_short": "textul este prea scurt sau lipsește",
    "string_pattern_mismatch": "format greșit",
    "string_unicode": "conține caractere invalide",
    "too_long": "are prea multe elemente",
    "too_short": "are prea puține elemente",
    "greater_than": "număr în afara limitelor",
    "greater_than_equal": "număr în afara limitelor",
    "less_than_equal": "număr în afara limitelor",
}


def readable(error: ValidationError) -> str:
    """Primele probleme dintr-o eroare Pydantic, pe înțelesul autorului."""
    lines = []
    for item in error.errors()[:4]:
        field = " › ".join(str(part) for part in item["loc"])
        message = _PROBLEMS.get(item["type"]) or str(item["msg"]).removeprefix("Value error, ")
        lines.append(f"{field}: {message}" if field else message)
    return "; ".join(lines)


def parse_file(raw: bytes) -> MissionFile:
    """Validare strictă: tipuri exacte, fără câmpuri necunoscute, lungimi și limite."""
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
    """Creează o misiune editabilă (niciodată șablon) dintr-un fișier deja validat."""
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
