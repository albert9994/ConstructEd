"""Player flow: account-free identity, joining a room, playing and the report."""
from __future__ import annotations

import unicodedata

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

import netinfo
import security
import services
from deps import DB, CurrentPlayer, player_from_request
from models import LiveSession, Mission, Player, Room, SessionParticipant
from qr import access_card_png, qr_png
from schemas import AdvanceIn, AnswerIn, ChestHelpIn, ChestIn, DiscoverIn, JoinIn, KeyIn, PinIn

router = APIRouter(prefix="/api", tags=["player"])


def resume_url(request: Request, player: Player) -> str:
    # The key sits after "#": browsers never send it to the server, so it stays out of logs.
    return f"{netinfo.public_base_url(request)}/join#k={player.player_uuid}"


def _player_view(db: Session, player: Player) -> dict:
    participations = db.scalars(
        select(SessionParticipant)
        .options(selectinload(SessionParticipant.session).selectinload(LiveSession.mission))
        .where(SessionParticipant.player_id == player.id)
        .order_by(SessionParticipant.started_at.desc(), SessionParticipant.id.desc())
        .limit(10)
    )
    return {
        "pin": player.access_pin,
        "games": [
            {
                "participant_id": p.id,
                "mission_title": p.session.mission.title,
                "display_name": p.display_name,
                "active": p.session.status != "completed" and p.completed_at is None,
                "percent": services.percent(p.total_score, p.max_possible_score),
            }
            for p in participations
        ],
    }


@router.post("/player/new", status_code=201)
def new_player(request: Request, response: Response, db: DB) -> dict:
    security.new_players.attempt(request)
    player = services.create_player(db)
    security.set_login_cookie(request, response, "player", player.id)
    return _player_view(db, player)


def _enter(
    request: Request, response: Response, db: Session, player: Player | None, message: str, attempt: float
) -> dict:
    if player is None:
        raise HTTPException(404, message)
    security.pin_failures.refund(request, attempt)
    security.set_login_cookie(request, response, "player", player.id)
    return _player_view(db, player)


@router.post("/player/login")
def pin_login(data: PinIn, request: Request, response: Response, db: DB) -> dict:
    attempt = security.pin_failures.attempt(request)
    player = db.scalar(select(Player).where(Player.access_pin == data.pin))
    message = "That PIN is not on file. Check the digits or choose “First time here”."
    return _enter(request, response, db, player, message, attempt)


@router.post("/player/resume")
def key_login(data: KeyIn, request: Request, response: Response, db: DB) -> dict:
    attempt = security.pin_failures.attempt(request)
    player = db.scalar(select(Player).where(Player.player_uuid == data.key))
    return _enter(request, response, db, player, "This access card is no longer valid. Sign in with your PIN.", attempt)


@router.post("/player/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(security.PLAYER_COOKIE)


@router.get("/player/me")
def me(request: Request, db: DB) -> dict:
    player = player_from_request(request, db)
    return {"player": _player_view(db, player) if player else None}


@router.get("/player/qr.png")
def my_qr(request: Request, player: CurrentPlayer) -> Response:
    return Response(qr_png(resume_url(request, player)), media_type="image/png", headers={"Cache-Control": "no-store"})


@router.get("/player/card.png")
def my_card(request: Request, player: CurrentPlayer) -> Response:
    return Response(
        access_card_png(player.access_pin, resume_url(request, player)),
        media_type="image/png",
        headers={
            "Content-Disposition": f'attachment; filename="access-card-{player.access_pin}.png"',
            "Cache-Control": "no-store",
        },
    )


def _session_by_code(request: Request, db: Session, code: str) -> LiveSession:
    attempt = security.code_failures.attempt(request)
    session = db.scalar(select(LiveSession).where(LiveSession.session_code == code.strip().upper()))
    if session is None:
        raise HTTPException(404, "No room matches that code. Check the characters on the main screen.")
    security.code_failures.refund(request, attempt)
    return session


def _existing_participation(db: Session, session_id: int, player_id: int) -> SessionParticipant | None:
    return db.scalar(
        select(SessionParticipant).where(
            SessionParticipant.session_id == session_id, SessionParticipant.player_id == player_id
        )
    )


@router.get("/room-code/{code}")
def lookup_code(code: str, request: Request, db: DB) -> dict:
    session = _session_by_code(request, db, code)
    player = player_from_request(request, db)
    joined = _existing_participation(db, session.id, player.id) if player else None
    if session.status == "completed" and joined is None:
        raise HTTPException(410, "This session has ended. Ask for a new code.")
    return {
        "code": session.session_code,
        "mission_title": session.mission.title,
        "category": session.mission.category,
        "identity_mode": session.identity_mode,
        "participant_id": joined.id if joined else None,
    }


# Characters that are invisible on screen although they are not classed as "control".
_BLANK = {"\u115f", "\u1160", "\u3164", "\uffa0", "\u2800"}


def _clean_name(raw: str) -> str:
    """Strip invisible and text-reversing characters; a letter typed two ways becomes one."""
    text = " ".join(unicodedata.normalize("NFKC", raw).split())
    # U+200D joins compound emoji, so it stays in the name (but is ignored when comparing, see _name_key).
    kept = (c for c in text if c == "\u200d" or (c not in _BLANK and unicodedata.category(c) not in {"Cc", "Cf", "Co", "Cs"}))
    return " ".join("".join(kept).split()).strip("\u200d ")


def _name_key(name: str) -> str:
    return "".join(c for c in name if c != "\u200d" and not "\ufe00" <= c <= "\ufe0f").casefold()


@router.post("/join")
def join(data: JoinIn, request: Request, player: CurrentPlayer, db: DB) -> dict:
    session = _session_by_code(request, db, data.code)
    joined = _existing_participation(db, session.id, player.id)
    if joined:  # coming back: keep the name, the room and the score
        return {"participant_id": joined.id}
    if session.status == "completed":
        raise HTTPException(410, "This session has ended. Ask for a new code.")

    name = _clean_name(data.display_name)
    identified = session.identity_mode == "identified"
    if identified and (len(name) < 3 or len(name.split()) < 2):
        raise HTTPException(422, "Enter your full real name (first and last).")
    if not identified and not 2 <= len(name) <= 24:
        raise HTTPException(422, "Choose a callsign of 2 to 24 characters.")

    key = _name_key(name)
    if identified:
        key = f"{key}#{player.id}"  # two players may share a name
    participant = SessionParticipant(
        session_id=session.id,
        player_id=player.id,
        display_name=name,
        display_name_key=key,
        max_possible_score=services.mission_max_score(session.mission),
    )
    db.add(participant)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        joined = _existing_participation(db, session.id, player.id)
        if joined:
            return {"participant_id": joined.id}
        raise HTTPException(409, "That callsign is already taken in this room. Pick another.") from None
    return {"participant_id": participant.id}


def _own_participant(db: Session, player: Player, participant_id: int) -> SessionParticipant:
    participant = db.scalar(
        select(SessionParticipant)
        .options(
            selectinload(SessionParticipant.submissions),
            selectinload(SessionParticipant.session)
            .selectinload(LiveSession.mission)
            .selectinload(Mission.rooms)
            .selectinload(Room.questions),
        )
        .where(SessionParticipant.id == participant_id)
    )
    if participant is None or participant.player_id != player.id:
        raise HTTPException(404, "There is no game like that for this PIN.")
    return participant


def _chest_view(chest: dict, progress: dict) -> dict:
    """The code and the secret file leave the server only once the player has earned them."""
    opened = progress["open"]
    return {
        "kind": chest["kind"],
        "title": chest["title"],
        "riddle": chest.get("riddle", ""),
        "digits": len(chest["code"]),
        "hints": [h for h in (chest.get("hint_first"), chest.get("hint_second")) if h],
        "open": opened,
        "helped": progress["helped"],
        "code": chest["code"] if progress["helped"] and not opened else None,
        "secret": {"title": chest["secret_title"], "text": chest["secret_text"]} if opened else None,
    }


def _play_state(participant: SessionParticipant) -> dict:
    session = participant.session
    mission = session.mission
    answered = {s.question_id: s for s in participant.submissions}
    if not mission.rooms:  # mission emptied after a session nobody answered
        raise HTTPException(410, "This mission is no longer available.")
    index = min(participant.current_room_index, len(mission.rooms) - 1)
    room = mission.rooms[index]
    progress = services.room_progress(participant, room)
    needs_chest = services.chest_blocks(participant, room)
    questions = []
    locked = False  # everything after the first unsolved gate stays closed
    for q in room.questions:
        submission = answered.get(q.id)
        behind_chest = needs_chest and q is room.questions[-1]
        if submission is None and (locked or behind_chest):
            # The text of a closed gate never reaches the browser.
            questions.append({
                "id": q.id, "q_type": q.q_type, "points": q.points, "locked": True, "submission": None,
                "needs_chest": behind_chest and not locked,
            })
            locked = True
            continue
        locked = submission is None
        item = {
            "id": q.id,
            "q_type": q.q_type,
            "prompt": q.prompt_text,
            "points": q.points,
            # Options yes; the correct answer and the rubric never reach the player before answering.
            "options": q.options_json if q.q_type != "free_text" else None,
            "min_words": (q.rubric_json or {}).get("min_words", 0) if q.q_type == "free_text" else 0,
            "console_title": (q.rubric_json or {}).get("channel_title", "") if q.q_type == "free_text" else "",
            "locked": False,
            "submission": services.submission_view(submission, q) if submission else None,
        }
        questions.append(item)
    started = participant.started_at
    return {
        "participant_id": participant.id,
        "display_name": participant.display_name,
        "status": session.status,
        "completed": participant.completed_at is not None,
        "mission": {
            "title": mission.title,
            "category": mission.category,
            "estimated_minutes": mission.estimated_minutes,
        },
        "room_index": index,
        "room_count": len(mission.rooms),
        "room": {
            "title": room.title,
            "story": room.narrative_story,
            "scene": room.scene_key,
            "clues": room.clues_json or [],
            "hints": [h for h in (room.hint_text, room.hint_detail) if h],
            "chest": _chest_view(room.chest_puzzle_json, progress) if room.chest_puzzle_json else None,
            "found": {key: progress[key] for key in ("seen", "flipped", "revealed", "flagged")},
            "questions": questions,
        },
        "score": participant.total_score,
        "max_score": participant.max_possible_score,
        "elapsed_seconds": int((services.utcnow() - started).total_seconds()),
    }


@router.get("/play/{participant_id}")
def state(participant_id: int, player: CurrentPlayer, db: DB) -> dict:
    return _play_state(_own_participant(db, player, participant_id))


@router.get("/play/{participant_id}/status")
def poll_status(participant_id: int, player: CurrentPlayer, db: DB) -> dict:
    participant = db.get(SessionParticipant, participant_id)
    if participant is None or participant.player_id != player.id:
        raise HTTPException(404, "There is no game like that for this PIN.")
    session = participant.session
    live = session.status != "completed"
    return {"status": session.status, "broadcast": services.broadcast_view(session) if live else None}


def _require_active(participant: SessionParticipant) -> None:
    if participant.session.status == "paused":
        raise HTTPException(423, "The session is paused. Wait for the signal.")
    if participant.session.status == "completed":
        raise HTTPException(410, "The session has ended.")


@router.post("/play/{participant_id}/answer")
def answer(participant_id: int, data: AnswerIn, player: CurrentPlayer, db: DB) -> dict:
    participant = _own_participant(db, player, participant_id)
    _require_active(participant)
    if participant.completed_at is not None:
        raise HTTPException(409, "You have already completed this mission.")
    room = participant.session.mission.rooms[participant.current_room_index]
    question = next((q for q in room.questions if q.id == data.question_id), None)
    if question is None:
        raise HTTPException(409, "That question is not part of the current room. Reload the page.")
    answered = {s.question_id for s in participant.submissions}
    if any(q.id not in answered for q in room.questions[: room.questions.index(question)]):
        raise HTTPException(409, "Clear the earlier gates first.")
    if question.id not in answered and question is room.questions[-1] and services.chest_blocks(participant, room):
        raise HTTPException(409, f"Crack “{room.chest_puzzle_json['title']}” in the scene first.")
    text = data.answer.strip()
    if not text:
        raise HTTPException(422, "Write or choose an answer before you transmit.")
    if question.q_type != "free_text" and text not in {o["id"] for o in question.options_json}:
        raise HTTPException(422, "Choose one of the options.")
    submission = services.submit_answer(db, participant, question, room, text)
    if submission is None:  # the session stopped while the answer was being graded
        db.refresh(participant.session, ["status"])
        _require_active(participant)
        raise HTTPException(409, "The session just changed state. Send again.")
    return {
        "submission": services.submission_view(submission, question),
        "score": participant.total_score,
    }


def _current_room(participant: SessionParticipant, room_index: int) -> Room:
    """The room the player is in right now; rejects actions left over from a stale page."""
    _require_active(participant)
    rooms = participant.session.mission.rooms
    if participant.completed_at is not None or room_index != participant.current_room_index or room_index >= len(rooms):
        raise HTTPException(409, "You have already moved to another room. Reload the page.")
    return rooms[room_index]


@router.post("/play/{participant_id}/discover", status_code=204)
def discover(participant_id: int, data: DiscoverIn, player: CurrentPlayer, db: DB) -> None:
    """Remember which evidence the player inspected or flagged (survives reloads and device changes)."""
    participant = _own_participant(db, player, participant_id)
    room = _current_room(participant, data.room_index)
    if data.clue >= len(room.clues_json or []):
        raise HTTPException(404, "There is no such evidence in this room.")

    def mark(entry: dict) -> None:
        # Flagging from the evidence list never counts as having inspected the item.
        if data.action == "unflagged":
            entry["flagged"] = [i for i in entry["flagged"] if i != data.clue]
            return
        keys = {"flagged"} if data.action == "flagged" else {"seen", data.action}
        for key in keys:
            entry[key] = sorted({*entry[key], data.clue})

    services.update_progress(db, participant, room, mark)


@router.post("/play/{participant_id}/chest")
def open_chest(participant_id: int, data: ChestIn, player: CurrentPlayer, db: DB) -> dict:
    participant = _own_participant(db, player, participant_id)
    room = _current_room(participant, data.room_index)
    chest = room.chest_puzzle_json
    if not chest:
        raise HTTPException(404, "This room has no lock.")
    # A wrong code is part of the game, not an HTTP error.
    if data.code != chest["code"]:
        return {"open": False}
    services.update_progress(db, participant, room, lambda entry: entry.update(open=True))
    return {"open": True}


@router.post("/play/{participant_id}/chest/help")
def chest_help(participant_id: int, data: ChestHelpIn, player: CurrentPlayer, db: DB) -> dict:
    """Last hint: reveal the code so nobody stays stuck (forfeits the bonus badge)."""
    participant = _own_participant(db, player, participant_id)
    room = _current_room(participant, data.room_index)
    chest = room.chest_puzzle_json
    if not chest:
        raise HTTPException(404, "This room has no lock.")
    if not services.room_progress(participant, room)["open"]:
        services.update_progress(db, participant, room, lambda entry: entry.update(helped=True))
    return {"code": chest["code"]}


@router.post("/play/{participant_id}/advance")
def advance(participant_id: int, data: AdvanceIn, player: CurrentPlayer, db: DB) -> dict:
    participant = _own_participant(db, player, participant_id)
    # Double-click or reload: the room is already open, return the current state.
    if participant.completed_at is not None or data.room_index != participant.current_room_index:
        return _play_state(participant)
    _require_active(participant)
    rooms = participant.session.mission.rooms
    answered = {s.question_id for s in participant.submissions}
    if any(q.id not in answered for q in rooms[participant.current_room_index].questions):
        raise HTTPException(409, "Answer every gate in this room first.")
    if participant.current_room_index + 1 < len(rooms):
        participant.current_room_index += 1
    else:
        services.finish_participant(participant)
    db.commit()
    return _play_state(participant)


@router.get("/play/{participant_id}/report")
def report(participant_id: int, player: CurrentPlayer, db: DB) -> dict:
    participant = _own_participant(db, player, participant_id)
    if participant.completed_at is None and participant.session.status != "completed":
        raise HTTPException(409, "The debrief opens after the last room.")
    return services.build_report(participant, is_author_view=False)
