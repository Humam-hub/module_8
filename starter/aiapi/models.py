"""Database tables (SQLModel: each class is a table AND a Pydantic model)."""
from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field


def now_iso() -> str:
    """Current UTC time as text (SQLite stores it as is)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Question(SQLModel, table=True):
    """One asked question and its answer."""

    id: Optional[int] = Field(default=None, primary_key=True)  # set by the database
    caller: str = Field(index=True)  # who asked (the API caller name)
    text: str  # the question
    answer: str  # the answer
    sources: str = ""  # source file names, comma separated
    provider: str = "mock"  # which provider answered
    created_at: str = Field(default_factory=now_iso)  # when


class Document(SQLModel, table=True):
    """One uploaded document (the file itself lives in the upload folder)."""

    id: Optional[int] = Field(default=None, primary_key=True)  # set by the database
    caller: str  # who uploaded it
    original_name: str  # the name the user gave (for display only, never used as a path)
    stored_name: str  # our random file name
    size_bytes: int  # file size
    created_at: str = Field(default_factory=now_iso)  # when


class Job(SQLModel, table=True):
    """A long-running task. Status: queued -> running -> complete | failed."""

    id: Optional[int] = Field(default=None, primary_key=True)  # set by the database
    kind: str = "report"  # what kind of job
    topic: str = ""  # input for the job
    caller: str = ""  # who started it
    status: str = "queued"  # queued | running | complete | failed
    result: str = ""  # the finished result (text)
    error: str = ""  # a short, safe error message when failed
    idempotency_key: Optional[str] = Field(default=None, index=True, unique=True)  # protects against duplicates
    created_at: str = Field(default_factory=now_iso)  # when created
    updated_at: str = Field(default_factory=now_iso)  # when last changed
