"""Game logic shared by the API and the seed."""
from __future__ import annotations

import copy
import secrets
import threading
import uuid
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import evaluator
from database import utcnow
from models import LiveSession, Mission, Player, Question, Room, SessionParticipant, Submission

# No 0/O, 1/I/L: the code is easy to copy from a screen.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

BADGES = {
    "education": [(85, "Master Communicator"), (70, "Confident Navigator"), (50, "Rising Explorer"), (0, "Explorer in Training")],
    "corporate": [(85, "Crisis Strategist"), (70, "Incident Commander"), (50, "Operations Analyst"), (0, "Developing Responder")],
}


def percent(score: float, maximum: float) -> int:
    return round(100 * score / maximum) if maximum else 0


def badge_for(category: str, value: int) -> str:
    return next(name for threshold, name in BADGES[category] if value >= threshold)


def mission_max_score(mission: Mission) -> float:
    return float(sum(q.points for room in mission.rooms for q in room.questions))


def mission_problems(mission: Mission) -> list[str]:
    """Why the mission cannot be launched (an empty list = ready)."""
    if not mission.rooms:
        return ["Add at least one room."]
    return [f"Room “{room.title}” has no questions." for room in mission.rooms if not room.questions]


def broadcast_view(session: LiveSession) -> dict | None:
    """The facilitator's latest message. Its age is computed on the server: a phone clock can be wrong."""
    if not session.broadcast_id or session.broadcast_at is None:
        return None
    return {
        "id": session.broadcast_id,
        "message": session.broadcast_text,
        "sent_at": session.broadcast_at.isoformat() + "Z",
        "age_seconds": max(0, int((utcnow() - session.broadcast_at).total_seconds())),
    }


def create_player(db: Session, pin: str | None = None) -> Player:
    for _ in range(50):
        candidate = pin
        if candidate is None:
            used = set(db.scalars(select(Player.access_pin)))
            free = 10000 - len(used)
            if free <= 0:
                raise RuntimeError("All 10,000 PINs are in use.")
            candidate = f"{secrets.randbelow(10000):04d}"
            if candidate in used:
                continue
        player = Player(player_uuid=str(uuid.uuid4()), access_pin=candidate)
        db.add(player)
        try:
            db.commit()
            return player
        except IntegrityError:
            db.rollback()
            if pin is not None:
                raise
    raise RuntimeError("Could not generate a unique PIN. Try again.")


def new_session_code(db: Session) -> str:
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        if db.scalar(select(LiveSession.id).where(LiveSession.session_code == code)) is None:
            return code


SAFE_BADGE = "Safecracker"
_progress_lock = threading.Lock()  # a single server process (see README)


def room_progress(participant: SessionParticipant, room: Room) -> dict[str, Any]:
    saved = (participant.progress_json or {}).get(str(room.id), {})
    return {"seen": [], "flipped": [], "revealed": [], "flagged": [], "open": False, "helped": False, **saved}


def update_progress(db: Session, participant: SessionParticipant, room: Room, change) -> None:
    """Read, modify and save under a lock, so two quick taps never overwrite each other."""
    with _progress_lock:
        db.refresh(participant, ["progress_json"])
        data = copy.deepcopy(participant.progress_json or {})
        entry = {**room_progress(participant, room), **data.get(str(room.id), {})}
        change(entry)
        data[str(room.id)] = entry
        participant.progress_json = data
        db.commit()


def chest_blocks(participant: SessionParticipant, room: Room) -> bool:
    """The room's last gate opens only after the lock is cracked (hints guarantee nobody stays stuck)."""
    return bool(room.chest_puzzle_json) and not room_progress(participant, room)["open"]


def safes(participant: SessionParticipant) -> dict[str, int]:
    states = []
    for index, room in enumerate(participant.session.mission.rooms):
        if not room.chest_puzzle_json:
            continue
        state = room_progress(participant, room)
        passed = participant.completed_at is not None or index < participant.current_room_index
        # A room passed with its lock still closed was played before locks existed: not counted.
        if state["open"] or not passed:
            states.append(state)
    return {
        "total": len(states),
        "opened": sum(s["open"] for s in states),
        "cracked": sum(s["open"] and not s["helped"] for s in states),
    }


def bonus_badge(participant: SessionParticipant) -> str:
    """Bonus badge, separate from the score: every lock cracked without asking for the code."""
    result = safes(participant)
    return SAFE_BADGE if result["total"] and result["cracked"] == result["total"] else ""


def refresh_totals(db: Session, participant: SessionParticipant) -> None:
    """The score is always the sum of the saved answers (no lost incremental updates)."""
    participant.total_score = round(
        db.scalar(
            select(func.coalesce(func.sum(Submission.score_awarded), 0.0)).where(
                Submission.participant_id == participant.id
            )
        ),
        1,
    )


def submit_answer(
    db: Session, participant: SessionParticipant, question: Question, room: Room, answer: str
) -> Submission | None:
    """One attempt per question; sending again returns the saved answer.

    None = the session is no longer active, so nothing was saved.
    """
    existing = select(Submission).where(
        Submission.participant_id == participant.id, Submission.question_id == question.id
    )
    saved = db.scalar(existing)
    if saved:
        return saved
    result = evaluator.evaluate(question, answer, room.passing_score_percent)
    submission = Submission(
        participant_id=participant.id,
        question_id=question.id,
        room_id=room.id,
        submitted_answer=answer,
        score_awarded=result["score"],
        max_score=result["max_score"],
        is_passed=result["is_passed"],
        feedback_json=result,
    )
    db.add(submission)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return db.scalar(existing)
    # After the flush we hold the write lock: a pause or an end cannot slip in before the commit.
    status = db.scalar(select(LiveSession.status).where(LiveSession.id == participant.session_id))
    if status != "active":
        db.rollback()
        return None
    refresh_totals(db, participant)
    db.commit()
    return submission


def finish_participant(participant: SessionParticipant) -> None:
    mission = participant.session.mission
    participant.completed_at = utcnow()
    participant.rank_badge = badge_for(mission.category, percent(participant.total_score, participant.max_possible_score))


def set_session_status(db: Session, session: LiveSession, status: str) -> bool:
    """False if the session had already ended.

    The condition lives inside the UPDATE, so a simultaneous "Resume" cannot reopen an ended session.
    """
    values: dict[str, Any] = {"status": status}
    if status == "completed":
        values["ended_at"] = utcnow()
    changed = db.execute(
        update(LiveSession).where(LiveSession.id == session.id, LiveSession.status != "completed").values(**values)
    ).rowcount
    if not changed:
        db.rollback()
        return False
    if status == "completed":
        # Scores are re-read only now, holding the write lock, so the badge sees every answer.
        participants = db.scalars(
            select(SessionParticipant)
            .where(SessionParticipant.session_id == session.id)
            .execution_options(populate_existing=True)
        )
        for participant in participants:
            if participant.rank_badge is None:  # unfinished: badge for what was solved
                participant.rank_badge = badge_for(
                    session.mission.category, percent(participant.total_score, participant.max_possible_score)
                )
    db.commit()
    return True


def option_text(question: Question, option_id: str | None) -> str:
    return next((o["text"] for o in question.options_json or [] if o["id"] == option_id), option_id or "")


def submission_view(submission: Submission, question: Question, is_author_view: bool = False) -> dict[str, Any]:
    feedback = evaluator.present_feedback(submission.feedback_json, is_author_view)
    view = {
        "question_id": question.id,
        "answer": submission.submitted_answer,
        "score": submission.score_awarded,
        "max_score": submission.max_score,
        "is_passed": submission.is_passed,
        "feedback": feedback,
    }
    if question.q_type != "free_text":
        view["answer_text"] = option_text(question, submission.submitted_answer)
        view["correct_text"] = option_text(question, question.correct_option_id)
    return view


def build_report(participant: SessionParticipant, is_author_view: bool = False) -> dict[str, Any]:
    session = participant.session
    mission = session.mission
    answered = {s.question_id: s for s in participant.submissions}
    reveal = session.status == "completed" or participant.completed_at is not None
    rooms = []
    for number, room in enumerate(mission.rooms, start=1):
        items = []
        for question in room.questions:
            submission = answered.get(question.id)
            item: dict[str, Any] = {
                "question_id": question.id,
                "q_type": question.q_type,
                "prompt": question.prompt_text,
                "competency": question.competency,
                "points": question.points,
                "submission": submission_view(submission, question, is_author_view) if submission else None,
            }
            if submission is None and reveal and question.q_type != "free_text":
                item["correct_text"] = option_text(question, question.correct_option_id)
            items.append(item)
        score = round(sum(answered[q.id].score_awarded for q in room.questions if q.id in answered), 1)
        maximum = float(sum(q.points for q in room.questions))
        rooms.append(
            {
                "number": number,
                "title": room.title,
                "score": score,
                "max_score": maximum,
                "percent": percent(score, maximum),
                "passed": percent(score, maximum) >= room.passing_score_percent,
                "passing_percent": room.passing_score_percent,
                "questions": items,
            }
        )
    value = percent(participant.total_score, participant.max_possible_score)
    return {
        "is_author_view": is_author_view,
        "participant_id": participant.id,
        "display_name": participant.display_name,
        "mission": {"title": mission.title, "category": mission.category},
        "identity_mode": session.identity_mode,
        "session_status": session.status,
        "completed": participant.completed_at is not None,
        "score": participant.total_score,
        "max_score": participant.max_possible_score,
        "percent": value,
        "rank_badge": participant.rank_badge,
        "safes": safes(participant),
        "bonus_badge": bonus_badge(participant),
        "rooms": rooms,
        "competencies": competency_scores(participant),
    }


def competency_scores(participant: SessionParticipant) -> list[dict[str, Any]]:
    totals: dict[str, list[float]] = {}
    for submission in participant.submissions:
        name = submission.question.competency or "General"
        bucket = totals.setdefault(name, [0.0, 0.0])
        bucket[0] += submission.score_awarded
        bucket[1] += submission.max_score
    return [{"name": n, "percent": percent(s, m)} for n, (s, m) in sorted(totals.items())]
