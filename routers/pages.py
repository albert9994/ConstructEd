"""HTML pages. Data is loaded from the API; only access is checked here."""
from __future__ import annotations

import os

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

import config
from deps import DB, author_from_request, player_from_request

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=config.BASE_DIR / "templates")


def render(request: Request, name: str, status_code: int = 200, **context) -> HTMLResponse:
    return templates.TemplateResponse(request, name, context, status_code=status_code)


def _author_page(request: Request, db, name: str, **context):
    author = author_from_request(request, db)
    if author is None:
        return RedirectResponse("/host", status_code=303)
    return render(request, name, author=author, **context)


@router.api_route("/", methods=["GET", "HEAD"])
def home(request: Request):
    return render(request, "index.html", demo_mode=config.DEMO_MODE)


@router.get("/host")
def auth_page(request: Request, db: DB):
    if author_from_request(request, db):
        return RedirectResponse("/dashboard", status_code=303)
    demo = {"email": config.DEMO_EMAIL, "password": config.DEMO_PASSWORD} if config.DEMO_MODE else None
    return render(request, "auth.html", demo=demo, allow_registration=config.ALLOW_REGISTRATION)


@router.get("/dashboard")
def dashboard(request: Request, db: DB):
    has_ai = any(os.getenv(name, "").strip() for name in ("GEMINI_API_KEY", "OPENAI_API_KEY"))
    return _author_page(request, db, "dashboard.html", nav="missions", has_ai=has_ai)


@router.get("/missions/{mission_id}")
def editor(mission_id: int, request: Request, db: DB):
    return _author_page(request, db, "editor.html", nav="missions", mission_id=mission_id)


@router.get("/sessions")
def sessions(request: Request, db: DB):
    return _author_page(request, db, "sessions.html", nav="sessions")


@router.get("/sessions/{session_id}")
def live(session_id: int, request: Request, db: DB):
    return _author_page(request, db, "live.html", nav="sessions", session_id=session_id)


@router.get("/sessions/{session_id}/projector")
def projector(session_id: int, request: Request, db: DB):
    return _author_page(request, db, "projector.html", nav="sessions", session_id=session_id)


@router.get("/players")
def players(request: Request, db: DB):
    return _author_page(request, db, "players.html", nav="players")


@router.get("/players/{player_id}")
def player_detail(player_id: int, request: Request, db: DB):
    return _author_page(request, db, "player_detail.html", nav="players", player_id=player_id)


@router.get("/results/{participant_id}")
def author_report(participant_id: int, request: Request, db: DB):
    return _author_page(
        request, db, "report.html", nav="players", report_url=f"/api/participants/{participant_id}/report"
    )


@router.get("/join")
def join_page(request: Request):
    return render(request, "join.html")


@router.get("/play/{participant_id}")
def play_page(participant_id: int, request: Request, db: DB):
    if player_from_request(request, db) is None:
        return RedirectResponse("/join", status_code=303)
    return render(request, "play.html", participant_id=participant_id)


@router.get("/report/{participant_id}")
def report_page(participant_id: int, request: Request, db: DB):
    if player_from_request(request, db) is None:
        return RedirectResponse("/join", status_code=303)
    return render(request, "report.html", nav=None, author=None, report_url=f"/api/play/{participant_id}/report")
