"""Liveness (/health) and readiness (/ready) endpoints. No authentication: platforms call them."""
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlmodel import Session

from ..config import Settings
from ..db import db_ok, get_session
from ..schemas import HealthOut
from .deps import get_settings

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health(settings: Settings = Depends(get_settings)):
    """Is the process alive? Deliberately trivial: no database, no model call."""
    return {"status": "ok", "version": settings.version}


@router.get("/ready")
def ready(settings: Settings = Depends(get_settings), session: Session = Depends(get_session)):
    """Can we serve traffic right now? Checks the database and the configuration."""
    checks = {"database": db_ok(session), "provider": settings.llm_provider}  # names only, never secrets
    if not checks["database"]:  # without the database we cannot serve traffic
        return JSONResponse(status_code=503, content={"status": "not_ready", "checks": checks})  # 503: not ready for traffic
    return {"status": "ready", "checks": checks}  # everything we need is working
