"""Fluxul jucătorului: identitate fără cont, intrare în cameră, joc și raport."""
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

router = APIRouter(prefix="/api", tags=["jucător"])


def resume_url(request: Request, player: Player) -> str:
    # Cheia stă după "#": browserul nu o trimite la server, deci nu apare în loguri.
    return f"{netinfo.public_base_url(request)}/intra#k={player.player_uuid}"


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
    message = "Nu găsesc acest PIN. Verifică cifrele sau alege „Prima dată aici”."
    return _enter(request, response, db, player, message, attempt)


@router.post("/player/resume")
def key_login(data: KeyIn, request: Request, response: Response, db: DB) -> dict:
    attempt = security.pin_failures.attempt(request)
    player = db.scalar(select(Player).where(Player.player_uuid == data.key))
    return _enter(request, response, db, player, "Legitimația nu mai este valabilă. Intră cu PIN-ul.", attempt)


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
            "Content-Disposition": f'attachment; filename="legitimatie-{player.access_pin}.png"',
            "Cache-Control": "no-store",
        },
    )


def _session_by_code(request: Request, db: Session, code: str) -> LiveSession:
    attempt = security.code_failures.attempt(request)
    session = db.scalar(select(LiveSession).where(LiveSession.session_code == code.strip().upper()))
    if session is None:
        raise HTTPException(404, "Nu există nicio cameră cu acest cod. Verifică literele de pe ecran.")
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
        raise HTTPException(410, "Sesiunea s-a încheiat. Cere un cod nou.")
    return {
        "code": session.session_code,
        "mission_title": session.mission.title,
        "category": session.mission.category,
        "identity_mode": session.identity_mode,
        "participant_id": joined.id if joined else None,
    }


# Caractere care nu se văd pe ecran, deși nu sunt clasificate ca „de control”.
_BLANK = {"\u115f", "\u1160", "\u3164", "\uffa0", "\u2800"}


def _clean_name(raw: str) -> str:
    """Scoate caracterele invizibile sau care inversează textul; „Ș” scris în două feluri devine același."""
    text = " ".join(unicodedata.normalize("NFKC", raw).split())
    # U+200D leagă emoji compuse, deci rămâne în nume (dar nu contează la comparare, vezi _name_key).
    kept = (c for c in text if c == "\u200d" or (c not in _BLANK and unicodedata.category(c) not in {"Cc", "Cf", "Co", "Cs"}))
    return " ".join("".join(kept).split()).strip("\u200d ")


def _name_key(name: str) -> str:
    return "".join(c for c in name if c != "\u200d" and not "\ufe00" <= c <= "\ufe0f").casefold()


@router.post("/join")
def join(data: JoinIn, request: Request, player: CurrentPlayer, db: DB) -> dict:
    session = _session_by_code(request, db, data.code)
    joined = _existing_participation(db, session.id, player.id)
    if joined:  # revenire: păstrăm numele, camera și scorul
        return {"participant_id": joined.id}
    if session.status == "completed":
        raise HTTPException(410, "Sesiunea s-a încheiat. Cere un cod nou.")

    name = _clean_name(data.display_name)
    identified = session.identity_mode == "identified"
    if identified and (len(name) < 3 or len(name.split()) < 2):
        raise HTTPException(422, "Scrie numele real complet (prenume și nume).")
    if not identified and not 2 <= len(name) <= 24:
        raise HTTPException(422, "Alege un nickname de 2 până la 24 de caractere.")

    key = _name_key(name)
    if identified:
        key = f"{key}#{player.id}"  # doi elevi pot avea același nume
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
        raise HTTPException(409, "Nickname-ul e deja luat în această cameră. Alege altul.") from None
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
        raise HTTPException(404, "Jocul nu există pentru acest PIN.")
    return participant


def _chest_view(chest: dict, progress: dict) -> dict:
    """Codul și proba secretă pleacă de pe server numai când jucătorul are dreptul să le vadă."""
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
    if not mission.rooms:  # misiune golită după o sesiune în care nimeni n-a răspuns
        raise HTTPException(410, "Misiunea nu mai este disponibilă.")
    index = min(participant.current_room_index, len(mission.rooms) - 1)
    room = mission.rooms[index]
    progress = services.room_progress(participant, room)
    needs_chest = services.chest_blocks(participant, room)
    questions = []
    locked = False  # tot ce urmează după primul lacăt nerezolvat rămâne închis
    for q in room.questions:
        submission = answered.get(q.id)
        behind_chest = needs_chest and q is room.questions[-1]
        if submission is None and (locked or behind_chest):
            # Cerința unui lacăt închis nu ajunge în browser.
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
            # Variantele da; răspunsul corect și baremul nu ajung la jucător înainte să răspundă.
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
            "found": {key: progress[key] for key in ("seen", "flipped", "revealed")},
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
        raise HTTPException(404, "Jocul nu există pentru acest PIN.")
    session = participant.session
    live = session.status != "completed"
    return {"status": session.status, "broadcast": services.broadcast_view(session) if live else None}


def _require_active(participant: SessionParticipant) -> None:
    if participant.session.status == "paused":
        raise HTTPException(423, "Sesiunea este în pauză. Așteaptă semnalul.")
    if participant.session.status == "completed":
        raise HTTPException(410, "Sesiunea s-a încheiat.")


@router.post("/play/{participant_id}/answer")
def answer(participant_id: int, data: AnswerIn, player: CurrentPlayer, db: DB) -> dict:
    participant = _own_participant(db, player, participant_id)
    _require_active(participant)
    if participant.completed_at is not None:
        raise HTTPException(409, "Ai terminat deja misiunea.")
    room = participant.session.mission.rooms[participant.current_room_index]
    question = next((q for q in room.questions if q.id == data.question_id), None)
    if question is None:
        raise HTTPException(409, "Întrebarea nu aparține camerei curente. Reîncarcă pagina.")
    answered = {s.question_id for s in participant.submissions}
    if any(q.id not in answered for q in room.questions[: room.questions.index(question)]):
        raise HTTPException(409, "Deblochează mai întâi lacătele de dinainte.")
    if question.id not in answered and question is room.questions[-1] and services.chest_blocks(participant, room):
        raise HTTPException(409, f"Deschide mai întâi „{room.chest_puzzle_json['title']}” din scenă.")
    text = data.answer.strip()
    if not text:
        raise HTTPException(422, "Scrie sau alege un răspuns înainte să trimiți.")
    if question.q_type != "free_text" and text not in {o["id"] for o in question.options_json}:
        raise HTTPException(422, "Alege una dintre variante.")
    submission = services.submit_answer(db, participant, question, room, text)
    if submission is None:  # sesiunea s-a oprit cât timp se evalua răspunsul
        db.refresh(participant.session, ["status"])
        _require_active(participant)
        raise HTTPException(409, "Sesiunea tocmai și-a schimbat starea. Trimite din nou.")
    return {
        "submission": services.submission_view(submission, question),
        "score": participant.total_score,
    }


def _current_room(participant: SessionParticipant, room_index: int) -> Room:
    """Camera în care se află jucătorul acum; refuză acțiuni rămase dintr-o pagină veche."""
    _require_active(participant)
    rooms = participant.session.mission.rooms
    if participant.completed_at is not None or room_index != participant.current_room_index or room_index >= len(rooms):
        raise HTTPException(409, "Ai trecut deja la altă cameră. Reîncarcă pagina.")
    return rooms[room_index]


@router.post("/play/{participant_id}/discover", status_code=204)
def discover(participant_id: int, data: DiscoverIn, player: CurrentPlayer, db: DB) -> None:
    """Ține minte ce probe a examinat jucătorul (inventarul rezistă la refresh și schimbarea telefonului)."""
    participant = _own_participant(db, player, participant_id)
    room = _current_room(participant, data.room_index)
    if data.clue >= len(room.clues_json or []):
        raise HTTPException(404, "Proba nu există în camera curentă.")

    def mark(entry: dict) -> None:
        for key in {"seen", data.action}:
            entry[key] = sorted({*entry[key], data.clue})

    services.update_progress(db, participant, room, mark)


@router.post("/play/{participant_id}/chest")
def open_chest(participant_id: int, data: ChestIn, player: CurrentPlayer, db: DB) -> dict:
    participant = _own_participant(db, player, participant_id)
    room = _current_room(participant, data.room_index)
    chest = room.chest_puzzle_json
    if not chest:
        raise HTTPException(404, "Camera nu are cufăr.")
    # Un cod greșit e parte din joc, nu o eroare HTTP.
    if data.code != chest["code"]:
        return {"open": False}
    services.update_progress(db, participant, room, lambda entry: entry.update(open=True))
    return {"open": True}


@router.post("/play/{participant_id}/chest/help")
def chest_help(participant_id: int, data: ChestHelpIn, player: CurrentPlayer, db: DB) -> dict:
    """Ultimul indiciu: arată cifrul, ca nimeni să nu rămână blocat la oră (fără badge bonus)."""
    participant = _own_participant(db, player, participant_id)
    room = _current_room(participant, data.room_index)
    chest = room.chest_puzzle_json
    if not chest:
        raise HTTPException(404, "Camera nu are cufăr.")
    if not services.room_progress(participant, room)["open"]:
        services.update_progress(db, participant, room, lambda entry: entry.update(helped=True))
    return {"code": chest["code"]}


@router.post("/play/{participant_id}/advance")
def advance(participant_id: int, data: AdvanceIn, player: CurrentPlayer, db: DB) -> dict:
    participant = _own_participant(db, player, participant_id)
    # Dublu-click sau refresh: camera a fost deja deschisă, întoarcem starea curentă.
    if participant.completed_at is not None or data.room_index != participant.current_room_index:
        return _play_state(participant)
    _require_active(participant)
    rooms = participant.session.mission.rooms
    answered = {s.question_id for s in participant.submissions}
    if any(q.id not in answered for q in rooms[participant.current_room_index].questions):
        raise HTTPException(409, "Răspunde la toate întrebările din cameră mai întâi.")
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
        raise HTTPException(409, "Raportul apare după ultima cameră.")
    return services.build_report(participant, is_author_view=False)
