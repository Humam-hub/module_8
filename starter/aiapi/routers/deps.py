"""Shared dependencies: settings, repository and provider (tests replace these with fakes)."""
from fastapi import Depends, Request
from sqlmodel import Session

from ..config import Settings
from ..db import get_session
from ..providers import Provider, build_provider
from ..repo import Repo


def get_settings(request: Request) -> Settings:
    """The settings object created in create_app()."""
    return request.app.state.settings


def get_repo(session: Session = Depends(get_session)) -> Repo:
    """A repository bound to this request's database session."""
    return Repo(session)


def get_provider(request: Request) -> Provider:
    """The model provider (mock by default). Override this dependency in tests."""
    return request.app.state.provider
