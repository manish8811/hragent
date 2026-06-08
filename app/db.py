import shutil
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _sqlite_path() -> Path | None:
    """Return the on-disk path for a sqlite:/// URL, else None for non-sqlite."""
    url = settings.database_url
    if not url.startswith("sqlite:///"):
        return None
    return Path(url.removeprefix("sqlite:///"))


def _rotate_backup() -> None:
    """Two-deep rolling backup of the SQLite file, taken on every startup.

    foo.db (current) → foo.db.bak (previous startup) → foo.db.bak.prev (the
    startup before that). If `foo.db` doesn't exist (e.g. after `rm`), this
    is a no-op — the existing .bak stays put so a wipe-then-restart cycle
    preserves recoverable data.
    """
    db_path = _sqlite_path()
    if db_path is None or not db_path.exists():
        return
    bak = Path(str(db_path) + ".bak")
    bak_prev = Path(str(db_path) + ".bak.prev")
    if bak.exists():
        shutil.move(str(bak), str(bak_prev))
    shutil.copy2(db_path, bak)


def init_db() -> None:
    from . import models  # noqa: F401 — ensure models are registered before create_all
    _rotate_backup()
    Base.metadata.create_all(bind=engine)
