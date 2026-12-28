"""Shared FastAPI dependencies."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

import config
import security
from database import get_db
from models import Author, Player

# scope="function": the connection is released before the response is sent (slow phone networks).
DB = Annotated[Session, Depends(get_db, scope="function")]


def author_from_request(request: Request, db: Session) -> Author | None:
    author_id = security.read_login_cookie(request, "author")
    author = db.get(Author, author_id) if author_id else None
    if author and not config.DEMO_MODE and author.email == config.DEMO_EMAIL:
        return None
    return author


def player_from_request(request: Request, db: Session) -> Player | None:
    player_id = security.read_login_cookie(request, "player")
    return db.get(Player, player_id) if player_id else None


def require_author(request: Request, db: DB) -> Author:
    author = author_from_request(request, db)
    if author is None:
        raise HTTPException(401, "Sign in as a facilitator to continue.")
    return author


def require_player(request: Request, db: DB) -> Player:
    player = player_from_request(request, db)
    if player is None:
        raise HTTPException(401, "Sign in again with your PIN.")
    return player


CurrentAuthor = Annotated[Author, Depends(require_author)]
CurrentPlayer = Annotated[Player, Depends(require_player)]
