"""Misiuni, camere, întrebări și asistentul de barem."""
from __future__ import annotations

import json
import re
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

import evaluator
import mission_io
import rubric_generator
import services
import wizard
from deps import DB, CurrentAuthor
from models import Author, LiveSession, Mission, Question, Room, SessionParticipant, Submission
from schemas import MissionIn, MoveIn, QuestionIn, RoomIn, RubricPreview, RubricRequest, WizardIn

router = APIRouter(prefix="/api", tags=["misiuni"])

_TREE = selectinload(Mission.rooms).selectinload(Room.questions)


def lock_reason(db: Session, mission_id: int) -> str:
    """Istoricul elevilor nu trebuie rescris, iar o sesiune în curs nu trebuie schimbată."""
    open_session = db.scalar(
        select(LiveSession.id).where(LiveSession.mission_id == mission_id, LiveSession.status != "completed")
    )
    if open_session:
        return "Misiunea are o sesiune deschisă. Încheie sesiunea sau duplică misiunea."
    answered = db.scalar(
        select(Submission.id)
        .join(SessionParticipant)
        .join(LiveSession)
        .where(LiveSession.mission_id == mission_id)
        .limit(1)
    )
    if answered:
        return "Misiunea are deja rezultate. Duplic-o ca să o modifici fără să strici istoricul."
    return ""


def _visible(db: Session, author: Author, mission_id: int) -> Mission:
    mission = db.scalar(select(Mission).options(_TREE).where(Mission.id == mission_id))
    if mission is None or (mission.author_id != author.id and not mission.is_template):
        raise HTTPException(404, "Misiunea nu există.")
    return mission


def _editable(db: Session, author: Author, mission_id: int) -> Mission:
    mission = _visible(db, author, mission_id)
    if mission.author_id != author.id:
        raise HTTPException(403, "Șablonul aparține altui cont. Duplică-l ca să îl modifici.")
    reason = lock_reason(db, mission.id)
    if reason:
        raise HTTPException(409, reason)
    return mission


def _room_for_edit(db: Session, author: Author, room_id: int) -> Room:
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(404, "Camera nu există.")
    _editable(db, author, room.mission_id)
    return room


def _question_for_edit(db: Session, author: Author, question_id: int) -> Question:
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(404, "Întrebarea nu există.")
    _room_for_edit(db, author, question.room_id)
    return question


def _summary(db: Session, mission: Mission, author: Author) -> dict:
    return {
        "id": mission.id,
        "title": mission.title,
        "description": mission.description,
        "category": mission.category,
        "estimated_minutes": mission.estimated_minutes,
        "is_template": mission.is_template,
        "is_owner": mission.author_id == author.id,
        "room_count": len(mission.rooms),
        "question_count": sum(len(r.questions) for r in mission.rooms),
        "session_count": db.scalar(
            select(func.count())
            .select_from(LiveSession)
            .where(LiveSession.mission_id == mission.id, LiveSession.author_id == author.id)
        ),
        "problems": services.mission_problems(mission),
    }


def _question_view(question: Question) -> dict:
    return {
        "id": question.id,
        "q_type": question.q_type,
        "prompt_text": question.prompt_text,
        "points": question.points,
        "options": question.options_json,
        "correct_option_id": question.correct_option_id,
        "rubric": question.rubric_json,
        "explanation": question.explanation,
        "competency": question.competency,
    }


@router.get("/missions")
def list_missions(author: CurrentAuthor, db: DB, category: Literal["education", "corporate"] | None = None) -> list[dict]:
    query = (
        select(Mission)
        .options(_TREE)
        .where(or_(Mission.author_id == author.id, Mission.is_template.is_(True)))
        .order_by(Mission.created_at.desc(), Mission.id)
    )
    if category:
        query = query.where(Mission.category == category)
    return [_summary(db, m, author) for m in db.scalars(query)]


@router.post("/missions", status_code=201)
def create_mission(data: MissionIn, author: CurrentAuthor, db: DB) -> dict:
    mission = Mission(author_id=author.id, **data.model_dump())
    db.add(mission)
    db.commit()
    return {"id": mission.id}


async def _file_body(request: Request) -> bytes:
    """Citește fișierul importat fără să accepte mai mult decât limita."""
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > mission_io.MAX_FILE_BYTES:
            raise HTTPException(413, "Fișierul e prea mare (cel mult 500 KB).")
    return bytes(body)


@router.post("/missions/import", status_code=201)
def import_mission(raw: Annotated[bytes, Depends(_file_body)], author: CurrentAuthor, db: DB) -> dict:
    try:
        data = mission_io.parse_file(raw)
    except ValueError as exc:
        raise HTTPException(422, f"Fișierul nu a fost importat. {exc}") from None
    mission = mission_io.create_mission(db, author.id, data)
    return {"id": mission.id, "title": mission.title}


@router.post("/missions/wizard", status_code=201)
def create_with_wizard(data: WizardIn, author: CurrentAuthor, db: DB) -> dict:
    try:
        mission_io.check_text(data.model_dump())
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    draft, source, note = wizard.generate(data)
    mission = mission_io.create_mission(db, author.id, draft)
    return {"id": mission.id, "source": source, "note": note}


@router.get("/missions/{mission_id}/export")
def export_mission(mission_id: int, author: CurrentAuthor, db: DB) -> Response:
    mission = _visible(db, author, mission_id)
    slug = re.sub(r"[^a-z0-9]+", "-", evaluator.strip_diacritics(mission.title.lower())).strip("-")[:60] or "misiune"
    return Response(
        json.dumps(mission_io.export_mission(mission), ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{slug}.json"', "Cache-Control": "no-store"},
    )


@router.get("/missions/{mission_id}")
def get_mission(mission_id: int, author: CurrentAuthor, db: DB) -> dict:
    mission = _visible(db, author, mission_id)
    locked = "" if mission.author_id == author.id else "Șablon partajat: duplică-l ca să îl modifici."
    return {
        **_summary(db, mission, author),
        "locked_reason": locked or lock_reason(db, mission.id),
        "rooms": [
            {
                "id": room.id,
                "title": room.title,
                "narrative_story": room.narrative_story,
                "passing_score_percent": room.passing_score_percent,
                "hint_text": room.hint_text,
                "hint_detail": room.hint_detail,
                "scene_key": room.scene_key,
                "clues": room.clues_json or [],
                "chest": room.chest_puzzle_json or None,
                "questions": [_question_view(q) for q in room.questions],
            }
            for room in mission.rooms
        ],
    }


@router.put("/missions/{mission_id}")
def update_mission(mission_id: int, data: MissionIn, author: CurrentAuthor, db: DB) -> dict:
    mission = _editable(db, author, mission_id)
    for key, value in data.model_dump().items():
        setattr(mission, key, value)
    db.commit()
    return {"id": mission.id}


@router.delete("/missions/{mission_id}", status_code=204)
def delete_mission(mission_id: int, author: CurrentAuthor, db: DB) -> Response:
    mission = _visible(db, author, mission_id)
    if mission.author_id != author.id:
        raise HTTPException(403, "Poți șterge doar misiunile tale.")
    if db.scalar(select(LiveSession.id).where(LiveSession.mission_id == mission.id).limit(1)):
        raise HTTPException(409, "Misiunea are sesiuni în istoric și nu poate fi ștearsă.")
    db.delete(mission)
    db.commit()
    return Response(status_code=204)


@router.post("/missions/{mission_id}/duplicate", status_code=201)
def duplicate_mission(mission_id: int, author: CurrentAuthor, db: DB) -> dict:
    source = _visible(db, author, mission_id)
    copy = Mission(
        author_id=author.id,
        title=f"{source.title[:150]} (copie)",
        description=source.description,
        category=source.category,
        estimated_minutes=source.estimated_minutes,
    )
    for room in source.rooms:
        new_room = Room(
            order_index=room.order_index,
            title=room.title,
            narrative_story=room.narrative_story,
            passing_score_percent=room.passing_score_percent,
            hint_text=room.hint_text,
            hint_detail=room.hint_detail,
            scene_key=room.scene_key,
            clues_json=list(room.clues_json or []),
            chest_puzzle_json=dict(room.chest_puzzle_json or {}),
        )
        for q in room.questions:
            new_room.questions.append(
                Question(
                    order_index=q.order_index,
                    q_type=q.q_type,
                    prompt_text=q.prompt_text,
                    points=q.points,
                    options_json=q.options_json,
                    correct_option_id=q.correct_option_id,
                    rubric_json=q.rubric_json,
                    explanation=q.explanation,
                    competency=q.competency,
                )
            )
        copy.rooms.append(new_room)
    db.add(copy)
    db.commit()
    return {"id": copy.id}


@router.post("/missions/{mission_id}/rooms", status_code=201)
def add_room(mission_id: int, data: RoomIn, author: CurrentAuthor, db: DB) -> dict:
    mission = _editable(db, author, mission_id)
    order = max((r.order_index for r in mission.rooms), default=-1) + 1
    room = Room(mission_id=mission.id, order_index=order, **data.columns())
    db.add(room)
    db.commit()
    return {"id": room.id}


@router.put("/rooms/{room_id}")
def update_room(room_id: int, data: RoomIn, author: CurrentAuthor, db: DB) -> dict:
    room = _room_for_edit(db, author, room_id)
    for key, value in data.columns(only_sent=True).items():
        setattr(room, key, value)
    db.commit()
    return {"id": room.id}


@router.delete("/rooms/{room_id}", status_code=204)
def delete_room(room_id: int, author: CurrentAuthor, db: DB) -> Response:
    db.delete(_room_for_edit(db, author, room_id))
    db.commit()
    return Response(status_code=204)


def _move(db: Session, siblings: list, item, direction: str) -> None:
    ordered = list(siblings)
    index = ordered.index(item)
    target = index - 1 if direction == "up" else index + 1
    if 0 <= target < len(ordered):
        ordered[index], ordered[target] = ordered[target], ordered[index]
    for position, sibling in enumerate(ordered):
        sibling.order_index = position
    db.commit()


@router.post("/rooms/{room_id}/move", status_code=204)
def move_room(room_id: int, data: MoveIn, author: CurrentAuthor, db: DB) -> Response:
    room = _room_for_edit(db, author, room_id)
    _move(db, room.mission.rooms, room, data.direction)
    return Response(status_code=204)


@router.post("/questions/{question_id}/move", status_code=204)
def move_question(question_id: int, data: MoveIn, author: CurrentAuthor, db: DB) -> Response:
    question = _question_for_edit(db, author, question_id)
    _move(db, question.room.questions, question, data.direction)
    return Response(status_code=204)


def _apply_question(question: Question, data: QuestionIn) -> None:
    question.q_type = data.q_type
    question.prompt_text = data.prompt_text
    question.points = data.points
    question.options_json = [o.model_dump() for o in data.options] if data.options else None
    question.correct_option_id = data.correct_option_id
    question.rubric_json = data.rubric.model_dump() if data.rubric else None
    question.explanation = data.explanation
    question.competency = data.competency.strip()


@router.post("/rooms/{room_id}/questions", status_code=201)
def add_question(room_id: int, data: QuestionIn, author: CurrentAuthor, db: DB) -> dict:
    room = _room_for_edit(db, author, room_id)
    question = Question(room_id=room.id, order_index=max((q.order_index for q in room.questions), default=-1) + 1)
    _apply_question(question, data)
    db.add(question)
    db.commit()
    return {"id": question.id}


@router.put("/questions/{question_id}")
def update_question(question_id: int, data: QuestionIn, author: CurrentAuthor, db: DB) -> dict:
    question = _question_for_edit(db, author, question_id)
    _apply_question(question, data)
    db.commit()
    return {"id": question.id}


@router.delete("/questions/{question_id}", status_code=204)
def delete_question(question_id: int, author: CurrentAuthor, db: DB) -> Response:
    db.delete(_question_for_edit(db, author, question_id))
    db.commit()
    return Response(status_code=204)


@router.post("/rubric/generate")
def generate_rubric(data: RubricRequest, author: CurrentAuthor) -> dict:
    return rubric_generator.generate_rubric(data.prompt_text, data.ideal_answer, data.language)


@router.post("/rubric/preview")
def preview_rubric(data: RubricPreview, author: CurrentAuthor) -> dict:
    result = evaluator.evaluate_free_text(data.answer, data.rubric.model_dump(), data.points)
    return evaluator.present_feedback(result, is_author_view=True)
