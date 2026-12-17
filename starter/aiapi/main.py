"""Application factory: wires settings, database, middleware, error handlers and routers together."""
import logging
import uuid
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlmodel import Session

from .config import Settings, get_settings
from .db import init_db, make_engine
from .errors import install_error_handlers
from .logging_setup import setup_logging
from .providers import build_provider
from .repo import Repo
from .routers import auth, documents, health, jobs, questions
from .security import RateLimiter

log = logging.getLogger("api")


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    """Build the app. Tests call this with their own settings (in-memory database, small limits)."""
    settings = settings or get_settings()
    setup_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(app.state.engine)  # start-up: create tables
        with Session(app.state.engine) as session:
            stale = Repo(session).fail_stale_jobs()  # recover jobs a crash left behind
        if stale:
            log.info("marked %d stale jobs as failed", stale)
        yield  # the app serves requests here
        app.state.engine.dispose()  # shutdown: close database connections

    app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan,
                  description="Ask questions about Orbit Labs documents. Auth: X-API-Key header or Bearer token.")
    app.state.settings = settings  # shared, replaceable in tests
    app.state.engine = make_engine(settings.database_url)  # database connection
    app.state.provider = build_provider(settings)  # mock or real model
    app.state.limiter = RateLimiter(settings.rate_limit_per_minute)  # per-caller rate limit

    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["X-API-Key", "Content-Type", "Authorization", "Idempotency-Key"])

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        """Add a request id, enforce the body-size limit and log one line per request."""
        rid = uuid.uuid4().hex[:8]  # short correlation id
        request.state.request_id = rid
        size = int(request.headers.get("content-length") or 0)  # declared body size
        if size > settings.max_body_bytes:  # refuse huge bodies early
            response = JSONResponse(status_code=413, content={"error": {"code": "BODY_TOO_LARGE", "message": "Request body is too large", "request_id": rid}})
        else:
            response = await call_next(request)  # run the route
        response.headers["X-Request-ID"] = rid  # give the id back to the client
        log.info("%s %s -> %s", request.method, request.url.path, response.status_code, extra={"request_id": rid})  # no bodies, no keys
        return response

    install_error_handlers(app)
    app.include_router(health.router)  # /health and /ready (no prefix)
    for r in (questions.router, documents.router, jobs.router, auth.router):
        app.include_router(r, prefix="/v1")  # versioned API
    return app


app = create_app()  # used by: uvicorn aiapi.main:app
