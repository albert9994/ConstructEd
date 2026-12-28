"""ConstructEd: playable missions for classrooms and crisis simulations for L&D.

Run (also reachable from phones on the same network):  python main.py
Development (this computer only):                      uvicorn main:app --reload
"""
from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

import config
import seed
from database import init_db
from routers import auth, demo, missions, pages, player, sessions

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed.seed_if_empty()
    seed.ensure_demo_host()
    seed.ensure_hackathon_templates()
    yield


# No /docs or /openapi.json: those pages load scripts from a CDN and expose the whole API schema.
app = FastAPI(title="ConstructEd", version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=config.BASE_DIR / "static"), name="static")
for module in (auth, demo, missions, sessions, player, pages):
    app.include_router(module.router)


@app.middleware("http")
async def same_origin_and_headers(request: Request, call_next):
    # CSRF protection: requests that change data must come from the same origin.
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Request refused: foreign origin."}, status_code=403)
    nonce = request.state.csp_nonce = secrets.token_urlsafe(16)
    response = await call_next(request)
    # Second barrier against XSS: only our own scripts run, nothing injected into the page.
    response.headers.setdefault(
        "Content-Security-Policy",
        f"default-src 'self'; script-src 'self' 'nonce-{nonce}'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    )
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """A short message the interface can show as is."""
    messages = []
    for error in exc.errors():
        field = " › ".join(str(part) for part in error["loc"] if part != "body")
        message = str(error["msg"]).removeprefix("Value error, ")
        messages.append(f"{field}: {message}" if field else message)
    return JSONResponse({"detail": "; ".join(messages[:4])}, status_code=422)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404 and not request.url.path.startswith("/api/"):
        return pages.render(request, "error.html", status_code=404)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


@app.exception_handler(OverflowError)
async def id_out_of_range(_request: Request, _exc: OverflowError) -> JSONResponse:
    """An ID larger than SQLite can hold cannot exist."""
    return JSONResponse({"detail": "No such item."}, status_code=404)


@app.api_route("/health", methods=["GET", "HEAD"], include_in_schema=False)
def health() -> dict:
    return {"ok": True}


if __name__ == "__main__":
    import uvicorn

    import netinfo

    address = netinfo.lan_ip()
    print(f"\n  ConstructEd\n  On this computer:  http://localhost:{config.PORT}")
    if address and config.HOST == "0.0.0.0":
        print(f"  From phones:       http://{address}:{config.PORT}\n")
    uvicorn.run(app, host=config.HOST, port=config.PORT)
