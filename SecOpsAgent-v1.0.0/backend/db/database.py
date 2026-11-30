"""SQLite 引擎与会话。"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from db.models import Base
from db.paths import DEFAULT_DB_PATH, PROJECT_ROOT, ensure_data_dirs

_engine = None
_SessionLocal: sessionmaker[Session] | None = None


def _env_file_database_url() -> str:
    from dotenv import dotenv_values

    env_path = PROJECT_ROOT / ".env"
    if not env_path.is_file():
        return ""
    val = dotenv_values(env_path).get("DATABASE_URL")
    return (str(val).strip() if val else "") or ""


def get_database_url() -> str:
    from db.app_settings import _read_blob_via_sqlite

    blob = _read_blob_via_sqlite()
    url = (blob.get("database_url") or "").strip() if blob else ""
    if url:
        return url
    url = _env_file_database_url()
    if url:
        return url
    ensure_data_dirs()
    return f"sqlite:///{DEFAULT_DB_PATH}"


def get_engine():
    global _engine, _SessionLocal
    if _engine is None:
        url = get_database_url()
        connect_args = {}
        if url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
        _engine = create_engine(url, future=True, connect_args=connect_args)

        if url.startswith("sqlite"):

            @event.listens_for(_engine, "connect")
            def _set_sqlite_pragma(dbapi_conn, _):  # noqa: ANN001
                cursor = dbapi_conn.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    get_engine()
    assert _SessionLocal is not None
    return _SessionLocal


@contextmanager
def session_scope() -> Generator[Session]:
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db() -> None:
    ensure_data_dirs()
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
