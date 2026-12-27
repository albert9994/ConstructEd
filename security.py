"""Parole (bcrypt), token-uri JWT în cookie HttpOnly și limitare de încercări."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import HTTPException, Request, Response

import config

ALGORITHM = "HS256"
AUTHOR_COOKIE = "ce_author"
PLAYER_COOKIE = "ce_player"
AUTHOR_TTL = timedelta(hours=12)
PLAYER_TTL = timedelta(days=180)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except ValueError:
        return False


def is_https(request: Request) -> bool:
    """HTTPS direct sau terminat de un reverse proxy / tunel (X-Forwarded-Proto).

    Antetul poate fi falsificat doar pentru propria cerere, iar efectul e un cookie mai strict.
    """
    forwarded = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    return request.url.scheme == "https" or forwarded == "https"


def set_login_cookie(request: Request, response: Response, kind: str, subject_id: int) -> None:
    name, ttl = (AUTHOR_COOKIE, AUTHOR_TTL) if kind == "author" else (PLAYER_COOKIE, PLAYER_TTL)
    token = jwt.encode(
        {"sub": str(subject_id), "typ": kind, "exp": datetime.now(timezone.utc) + ttl},
        config.SECRET_KEY,
        algorithm=ALGORITHM,
    )
    response.set_cookie(
        name,
        token,
        max_age=int(ttl.total_seconds()),
        httponly=True,
        samesite="lax",
        # Pe rețeaua locală aplicația rulează pe HTTP; Secure doar când cererea e HTTPS.
        secure=is_https(request),
    )


def read_login_cookie(request: Request, kind: str) -> int | None:
    token = request.cookies.get(AUTHOR_COOKIE if kind == "author" else PLAYER_COOKIE)
    if not token:
        return None
    try:
        data = jwt.decode(token, config.SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.InvalidTokenError:
        return None
    return int(data["sub"]) if data.get("typ") == kind else None


class RateLimiter:
    """Fereastră glisantă în memorie, per cheie (de regulă IP-ul clientului)."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _trim(self, key: str) -> deque[float]:
        hits = self._hits[key]
        cutoff = time.monotonic() - self.window
        while hits and hits[0] < cutoff:
            hits.popleft()
        return hits

    def attempt(self, request: Request) -> float:
        """Numără încercarea înainte de a o verifica, ca cererile paralele să nu treacă toate de limită."""
        with self._lock:
            hits = self._trim(client_key(request))
            if len(hits) >= self.limit:
                raise HTTPException(429, "Prea multe încercări. Așteaptă câteva minute și încearcă din nou.")
            stamp = time.monotonic()
            hits.append(stamp)
            return stamp

    def refund(self, request: Request, stamp: float) -> None:
        """O încercare reușită nu se numără."""
        with self._lock:
            hits = self._trim(client_key(request))
            if stamp in hits:
                hits.remove(stamp)


def client_key(request: Request) -> str:
    return request.client.host if request.client else "necunoscut"


login_failures = RateLimiter(limit=10, window_seconds=300)
pin_failures = RateLimiter(limit=20, window_seconds=300)
code_failures = RateLimiter(limit=40, window_seconds=300)
new_players = RateLimiter(limit=150, window_seconds=600)
