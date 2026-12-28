"""Sign-up and sign-in for authors (teacher / HR)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

import config
import security
from deps import DB, CurrentAuthor
from models import Author
from schemas import LoginIn, RegisterIn

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Hash used when the email does not exist, so both answers take the same time.
_DUMMY_HASH = security.hash_password("no-such-password")


def _view(author: Author) -> dict:
    return {"id": author.id, "email": author.email, "full_name": author.full_name, "role_type": author.role_type}


@router.post("/register", status_code=201)
def register(data: RegisterIn, request: Request, response: Response, db: DB) -> dict:
    if not config.ALLOW_REGISTRATION:
        raise HTTPException(403, "The administrator has closed account creation.")
    author = Author(
        email=data.email,
        password_hash=security.hash_password(data.password),
        full_name=data.full_name,
        role_type=data.role_type,
    )
    db.add(author)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists.") from None
    security.set_login_cookie(request, response, "author", author.id)
    return _view(author)


@router.post("/login")
def login(data: LoginIn, request: Request, response: Response, db: DB) -> dict:
    attempt = security.login_failures.attempt(request)
    author = db.scalar(select(Author).where(Author.email == data.email))
    valid = security.verify_password(data.password, author.password_hash if author else _DUMMY_HASH)
    if author and not config.DEMO_MODE and author.email == config.DEMO_EMAIL:
        valid = False
    if not (author and valid):
        raise HTTPException(401, "Wrong email or password.")
    security.login_failures.refund(request, attempt)
    security.set_login_cookie(request, response, "author", author.id)
    return _view(author)


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(security.AUTHOR_COOKIE)


@router.get("/me")
def me(author: CurrentAuthor) -> dict:
    return _view(author)
