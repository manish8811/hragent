from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .auth import router as auth_router
from .config import settings
from .db import init_db
from .routes import router as api_router

ROOT = Path(__file__).resolve().parent.parent

app = FastAPI(title=settings.app_name)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret,
    session_cookie="hragent_session",
    same_site="lax",
    https_only=False,  # flip to True when serving over HTTPS in production
    max_age=60 * 60 * 24 * 7,  # one week
)

app.include_router(auth_router)
app.include_router(api_router)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.on_event("startup")
def _startup() -> None:
    init_db()


@app.get("/", response_class=HTMLResponse)
def index():
    return (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
