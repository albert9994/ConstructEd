"""Sesiuni live, monitorizare și analiză longitudinală (doar autori)."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

import export
import netinfo
import services
from deps import DB, CurrentAuthor
from models import Author, LiveSession, Mission, Player, Room, SessionParticipant, Submission
from qr import qr_png
from schemas import BroadcastIn, SessionIn, StatusIn

router = APIRouter(prefix="/api", tags=["sesiuni"])

_SESSION_TREE = (
    selectinload(LiveSession.mission).selectinload(Mission.rooms).selectinload(Room.questions),
    selectinload(LiveSession.participants).selectinload(SessionParticipant.submissions),
)


def _own_session(db: Session, author: Author, session_id: int) -> LiveSession:
    session = db.scalar(select(LiveSession).options(*_SESSION_TREE).where(LiveSession.id == session_id))
    if session is None or session.author_id != author.id:
        raise HTTPException(404, "Sesiunea nu există.")
    return session


def join_url(request: Request, code: str) -> str:
    return f"{netinfo.public_base_url(request)}/intra?cod={code}"


@router.post("/sessions", status_code=201)
def launch(data: SessionIn, author: CurrentAuthor, db: DB) -> dict:
    mission = db.get(Mission, data.mission_id)
    if mission is None or (mission.author_id != author.id and not mission.is_template):
        raise HTTPException(404, "Misiunea nu există.")
    problems = services.mission_problems(mission)
    if problems:
        raise HTTPException(422, " ".join(problems))
    session = LiveSession(
        mission_id=mission.id,
        author_id=author.id,
        session_code=services.new_session_code(db),
        identity_mode=data.identity_mode,
    )
    db.add(session)
    db.commit()
    return {"id": session.id, "session_code": session.session_code}


@router.get("/sessions")
def list_sessions(author: CurrentAuthor, db: DB) -> list[dict]:
    sessions = db.scalars(
        select(LiveSession)
        .options(selectinload(LiveSession.mission), selectinload(LiveSession.participants))
        .where(LiveSession.author_id == author.id)
        .order_by(LiveSession.created_at.desc(), LiveSession.id.desc())
    )
    return [
        {
            "id": s.id,
            "session_code": s.session_code,
            "mission_title": s.mission.title,
            "category": s.mission.category,
            "identity_mode": s.identity_mode,
            "status": s.status,
            "created_at": s.created_at.isoformat() + "Z",
            "participant_count": len(s.participants),
        }
        for s in sessions
    ]


@router.get("/sessions/{session_id}/live")
def live(session_id: int, request: Request, author: CurrentAuthor, db: DB) -> dict:
    session = _own_session(db, author, session_id)
    rooms = session.mission.rooms
    question_count = sum(len(r.questions) for r in rooms)

    participants = []
    stats: dict[int, list[float]] = {}  # question_id -> [răspunsuri, procent cumulat, greșite]
    for p in session.participants:
        for s in p.submissions:
            bucket = stats.setdefault(s.question_id, [0, 0.0, 0])
            bucket[0] += 1
            bucket[1] += s.score_awarded / s.max_score if s.max_score else 0
            bucket[2] += not s.is_passed
        done = p.completed_at is not None
        participants.append(
            {
                "id": p.id,
                "player_id": p.player_id,
                "display_name": p.display_name,
                "room_number": len(rooms) if done else min(p.current_room_index + 1, len(rooms)),
                "rooms_done": len(rooms) if done else p.current_room_index,
                "answered": len(p.submissions),
                "score": p.total_score,
                "max_score": p.max_possible_score,
                "completed": done,
                "rank_badge": p.rank_badge,
            }
        )
    # Ordine alfabetică, nu după scor: dashboard-ul poate ajunge pe videoproiector.
    participants.sort(key=lambda item: item["display_name"].casefold())

    heatmap = []
    for room_number, room in enumerate(rooms, start=1):
        for question_number, q in enumerate(room.questions, start=1):
            count, ratio, wrong = stats.get(q.id, [0, 0.0, 0])
            heatmap.append(
                {
                    "label": f"C{room_number}.{question_number}",
                    "room": room.title,
                    "prompt": q.prompt_text,
                    "q_type": q.q_type,
                    "answered": count,
                    "average_percent": round(100 * ratio / count) if count else None,
                    "error_percent": round(100 * wrong / count) if count else None,
                }
            )

    url = join_url(request, session.session_code)
    return {
        "id": session.id,
        "session_code": session.session_code,
        "status": session.status,
        "identity_mode": session.identity_mode,
        "mission_title": session.mission.title,
        "category": session.mission.category,
        "room_count": len(rooms),
        "question_count": question_count,
        "join_url": url,
        "warning": netinfo.phone_access_warning(request),
        "broadcast": services.broadcast_view(session),
        "participants": participants,
        "heatmap": heatmap,
        # Pentru videoproiector: doar numere, fără nume și scoruri.
        "class_map": [
            {
                "number": number,
                "title": room.title,
                "count": sum(not p["completed"] and p["room_number"] == number for p in participants),
            }
            for number, room in enumerate(rooms, start=1)
        ],
        "escaped": sum(p["completed"] for p in participants),
    }


@router.post("/sessions/{session_id}/status")
def change_status(session_id: int, data: StatusIn, author: CurrentAuthor, db: DB) -> dict:
    session = _own_session(db, author, session_id)
    if not services.set_session_status(db, session, data.status):
        raise HTTPException(409, "Sesiunea este deja încheiată.")
    return {"status": session.status}


@router.post("/sessions/{session_id}/broadcast")
def broadcast(session_id: int, data: BroadcastIn, author: CurrentAuthor, db: DB) -> dict:
    session = _own_session(db, author, session_id)
    if session.status == "completed":
        raise HTTPException(409, "Sesiunea s-a încheiat, nu mai are cine primi mesajul.")
    session.broadcast_text = " ".join(data.message.split())
    session.broadcast_id = LiveSession.broadcast_id + 1  # incrementare în SQL: două click-uri nu iau același id
    session.broadcast_at = services.utcnow()
    db.commit()
    db.refresh(session, ["broadcast_id"])
    return services.broadcast_view(session)


@router.get("/sessions/{session_id}/export.csv")
def export_csv(session_id: int, author: CurrentAuthor, db: DB) -> Response:
    session = _own_session(db, author, session_id)
    stamp = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d")
    return Response(
        export.session_csv(session),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="constructed-{session.session_code}-{stamp}.csv"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/sessions/{session_id}/qr.png")
def session_qr(session_id: int, request: Request, author: CurrentAuthor, db: DB) -> Response:
    session = _own_session(db, author, session_id)
    return Response(qr_png(join_url(request, session.session_code)), media_type="image/png")


@router.get("/participants/{participant_id}/report")
def participant_report(participant_id: int, author: CurrentAuthor, db: DB) -> dict:
    participant = db.get(SessionParticipant, participant_id)
    if participant is None or participant.session.author_id != author.id:
        raise HTTPException(404, "Participantul nu există.")
    return services.build_report(participant, is_author_view=True)


def _own_participations(db: Session, author: Author, player_id: int | None = None) -> list[SessionParticipant]:
    query = (
        select(SessionParticipant)
        .join(LiveSession)
        .options(
            selectinload(SessionParticipant.session).selectinload(LiveSession.mission),
            selectinload(SessionParticipant.submissions).selectinload(Submission.question),
        )
        .where(LiveSession.author_id == author.id)
        .order_by(SessionParticipant.started_at, SessionParticipant.id)
    )
    if player_id is not None:
        query = query.where(SessionParticipant.player_id == player_id)
    return list(db.scalars(query))


def _declared_name(items: list[SessionParticipant]) -> str | None:
    """Numele real doar din sesiunile identificate ale acestui autor, niciodată din ale altora."""
    names = [p.display_name for p in items if p.session.identity_mode == "identified"]
    return names[-1] if names else None


@router.get("/players")
def list_players(author: CurrentAuthor, db: DB) -> list[dict]:
    grouped: dict[int, list[SessionParticipant]] = {}
    for participation in _own_participations(db, author):
        grouped.setdefault(participation.player_id, []).append(participation)
    result = []
    for player_id, items in grouped.items():
        player = db.get(Player, player_id)
        scored = [services.percent(p.total_score, p.max_possible_score) for p in items if p.submissions]
        result.append(
            {
                "id": player.id,
                "pin": player.access_pin,
                "real_name": _declared_name(items),
                "nicknames": sorted({p.display_name for p in items if p.session.identity_mode == "anonymous"}),
                "sessions": len(items),
                "average_percent": round(sum(scored) / len(scored)) if scored else None,
                "last_played": items[-1].started_at.isoformat() + "Z",
            }
        )
    return sorted(result, key=lambda r: r["last_played"], reverse=True)


@router.get("/players/{player_id}/history")
def player_history(player_id: int, author: CurrentAuthor, db: DB) -> dict:
    items = _own_participations(db, author, player_id)
    player = db.get(Player, player_id)
    if player is None or not items:
        raise HTTPException(404, "Jucătorul nu a participat la sesiunile tale.")

    runs = []
    competencies: dict[str, list[dict]] = {}
    for p in items:
        value = services.percent(p.total_score, p.max_possible_score)
        date = p.started_at.isoformat() + "Z"
        runs.append(
            {
                "participant_id": p.id,
                "date": date,
                "mission_title": p.session.mission.title,
                "category": p.session.mission.category,
                "identity_mode": p.session.identity_mode,
                "display_name": p.display_name,
                "score": p.total_score,
                "max_score": p.max_possible_score,
                "percent": value,
                "completed": p.completed_at is not None,
                "rank_badge": p.rank_badge,
            }
        )
        for item in services.competency_scores(p):
            competencies.setdefault(item["name"], []).append({"date": date, "percent": item["percent"]})

    return {
        "id": player.id,
        "pin": player.access_pin,
        "real_name": _declared_name(items),
        "created_at": player.created_at.isoformat() + "Z",
        "runs": runs,
        "competencies": [
            {
                "name": name,
                "points": points,
                "latest": points[-1]["percent"],
                "change": points[-1]["percent"] - points[0]["percent"] if len(points) > 1 else None,
            }
            for name, points in sorted(competencies.items())
        ],
    }
