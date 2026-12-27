"""ConstructEd: misiuni interactive pentru clasă și simulări de criză pentru L&D.

Pornire (accesibil și de pe telefoane din aceeași rețea):  python main.py
Dezvoltare (doar pe acest calculator):                      uvicorn main:app --reload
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
from routers import auth, missions, pages, player, sessions

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed.seed_if_empty()
    seed.upgrade_demo_content()
    seed.add_missing_templates()
    yield


# Fără /docs și /openapi.json: paginile acelea încarcă scripturi de pe un CDN și expun toată schema API-ului.
app = FastAPI(title="ConstructEd", version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=config.BASE_DIR / "static"), name="static")
for module in (auth, missions, sessions, player, pages):
    app.include_router(module.router)


@app.middleware("http")
async def same_origin_and_headers(request: Request, call_next):
    # Protecție CSRF: cererile care modifică date trebuie să vină din aceeași origine.
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Cerere respinsă: origine străină."}, status_code=403)
    nonce = request.state.csp_nonce = secrets.token_urlsafe(16)
    response = await call_next(request)
    # A doua barieră contra XSS: rulează doar scripturile noastre, nimic injectat în pagină.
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
    """Mesaj scurt, pe care interfața îl poate afișa direct."""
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
    """Un ID mai mare decât încape în SQLite nu poate exista."""
    return JSONResponse({"detail": "Identificator inexistent."}, status_code=404)


@app.get("/health", include_in_schema=False)
def health() -> dict:
    return {"ok": True}


if __name__ == "__main__":
    import uvicorn

    import netinfo

    address = netinfo.lan_ip()
    print(f"\n  ConstructEd\n  Pe acest calculator:  http://localhost:{config.PORT}")
    if address and config.HOST == "0.0.0.0":
        print(f"  De pe telefoane:      http://{address}:{config.PORT}\n")
    uvicorn.run(app, host=config.HOST, port=config.PORT)
