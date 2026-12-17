"""Pydantic schemas: the API contract (what clients send and receive)."""
from typing import Optional
from pydantic import BaseModel, Field


class QuestionIn(BaseModel):
    """Body of POST /v1/questions."""

    text: str = Field(min_length=3, max_length=500)  # the question
    top_k: int = Field(default=3, ge=1, le=10)  # how many passages to use


class QuestionOut(BaseModel):
    """What we return for a question."""

    id: int  # database id
    text: str  # the question
    answer: str  # the answer
    sources: list[str]  # files the answer is based on
    provider: str  # which provider answered
    created_at: str  # when


class DocumentOut(BaseModel):
    """What we return after an upload."""

    id: int  # database id
    original_name: str  # name shown to people
    size_bytes: int  # size of the file
    created_at: str  # when


class ReportIn(BaseModel):
    """Body of POST /v1/reports."""

    topic: str = Field(min_length=3, max_length=100)  # what the report is about


class JobOut(BaseModel):
    """A job and its progress."""

    id: int  # job id (use it to poll)
    kind: str  # report
    status: str  # queued | running | complete | failed
    result: str = ""  # filled when complete
    error: str = ""  # filled when failed
    created_at: str  # when started
    updated_at: str  # last change


class TokenOut(BaseModel):
    """A signed token (JWT) for the Authorization: Bearer header."""

    access_token: str  # the token
    token_type: str = "bearer"  # always bearer
    expires_in_minutes: int  # lifetime


class HealthOut(BaseModel):
    """Result of /health and /ready."""

    status: str  # ok | ready | not_ready
    version: Optional[str] = None  # API version
    checks: Optional[dict] = None  # readiness details (no secrets)
