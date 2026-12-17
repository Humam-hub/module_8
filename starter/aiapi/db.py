"""Database engine and session helpers."""
from typing import Iterator
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine, text
from fastapi import Request

from . import models  # noqa: F401  (importing registers the tables)


def make_engine(url: str):
    """Create an engine. In-memory SQLite needs a special pool so all sessions share one database."""
    if url in ("sqlite://", "sqlite:///:memory:"):
        return create_engine(url, connect_args={"check_same_thread": False}, poolclass=StaticPool)  # tests
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})  # file database
    return create_engine(url)  # e.g. PostgreSQL


def init_db(engine) -> None:
    """Create missing tables (for real projects use Alembic migrations instead)."""
    SQLModel.metadata.create_all(engine)


def get_session(request: Request) -> Iterator[Session]:
    """FastAPI dependency: one session per request, closed afterwards."""
    with Session(request.app.state.engine) as session:  # engine is created in create_app()
        yield session


def db_ok(session: Session) -> bool:
    """Readiness check: can we run a trivial query?"""
    try:
        session.exec(text("SELECT 1"))  # cheap query
        return True
    except Exception:  # any failure means "not ready"
        return False
