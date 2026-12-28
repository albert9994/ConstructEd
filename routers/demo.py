"""Judge mode: one click drops a visitor into a live demo mission (DEMO_MODE only)."""
from __future__ import annotations

import secrets
import threading
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import config
import security
import seed
import services
from deps import DB, player_from_request
from models import Author, LiveSession, Mission, SessionParticipant
from schemas import Strict

router = APIRouter(prefix="/api/demo", tags=["demo"])

SCENARIOS = {
    "capstone": seed.CAPSTONE,
    "breach": seed.BREACH,
    "crisis": seed.CRISIS,
    "museum": seed.MUSEUM,
    "london": seed.LONDON,
}
DEFAULT_SCENARIO = "capstone"
CALLSIGNS = ("Falcon", "Raven", "Atlas", "Nova", "Cipher", "Vector", "Echo", "Orion")
_demo_session_lock = threading.Lock()


class DemoIn(Strict):
    scenario: Literal["capstone", "breach", "crisis", "museum", "london"] = DEFAULT_SCENARIO


def _demo_session(db: Session, scenario: str) -> LiveSession:
    """The newest running anonymous session of the scenario, or a fresh one."""
    author = db.scalar(select(Author).where(Author.email == config.DEMO_EMAIL)) if config.DEMO_MODE else None
    if author is None:
        raise HTTPException(404, "Instant Demo is switched off on this server.")
    mission = db.scalar(
        select(Mission).where(
            Mission.author_id == author.id, Mission.is_template.is_(True),
            Mission.title == SCENARIOS[scenario]["title"],
        )
    )
    if mission is None:
        raise HTTPException(404, "The demo scenario is missing. Run: python seed.py --reset")
    with _demo_session_lock:
        session = db.scalar(
            select(LiveSession)
            .where(
                LiveSession.mission_id == mission.id, LiveSession.author_id == author.id,
                LiveSession.status == "active", LiveSession.identity_mode == "anonymous",
            )
            .order_by(LiveSession.id.desc())
        )
        if session is None:
            session = LiveSession(
                mission_id=mission.id, author_id=author.id,
                session_code=services.new_session_code(db), identity_mode="anonymous",
            )
            db.add(session)
            db.commit()
            db.refresh(session)
    return session


@router.post("/launch")
def launch(data: DemoIn, request: Request, response: Response, db: DB) -> dict:
    session = _demo_session(db, data.scenario)
    player = player_from_request(request, db)
    if player:
        joined = db.scalar(
            select(SessionParticipant).where(
                SessionParticipant.session_id == session.id, SessionParticipant.player_id == player.id
            )
        )
        if joined and joined.completed_at is None:
            return {"participant_id": joined.id}
        if joined:  # that run is over: a fresh identity gives a fresh run
            player = None
    if player is None:
        security.new_players.attempt(request)
        player = services.create_player(db)
        security.set_login_cookie(request, response, "player", player.id)

    for _ in range(20):
        name = f"{secrets.choice(CALLSIGNS)}-{secrets.randbelow(900) + 100}"
        participant = SessionParticipant(
            session_id=session.id, player_id=player.id, display_name=name, display_name_key=name.casefold(),
            max_possible_score=services.mission_max_score(session.mission),
        )
        db.add(participant)
        try:
            db.commit()
            return {"participant_id": participant.id}
        except IntegrityError:
            db.rollback()
    raise HTTPException(409, "Could not reserve a callsign. Try again.")


@router.post("/host")
def host(request: Request, response: Response, db: DB) -> dict:
    """Open the facilitator's control room for the default instant demo with the demo account."""
    session = _demo_session(db, DEFAULT_SCENARIO)
    security.set_login_cookie(request, response, "author", session.author_id)
    return {"session_id": session.id}
