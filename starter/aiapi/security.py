"""Authentication (API key or JWT), authorization (roles) and rate limiting."""
import hmac
import time
import datetime
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Optional

import jwt  # PyJWT
from fastapi import Depends, Header, Request

from .config import Settings
from .errors import AppError


@dataclass
class Caller:
    """Who is calling: a name and a role (reader, editor or admin)."""

    name: str
    role: str


def get_settings_dep(request: Request) -> Settings:
    """Settings are stored on the app at start-up so tests can replace them."""
    return request.app.state.settings


def make_token(settings: Settings, caller: Caller) -> str:
    """Create a signed token that expires. In production an identity provider issues these."""
    exp = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=settings.jwt_minutes)  # expiry time
    return jwt.encode({"sub": caller.name, "role": caller.role, "exp": exp}, settings.jwt_secret, algorithm="HS256")


def read_token(settings: Settings, token: str) -> Caller:
    """Verify signature and expiry; return the caller or raise 401."""
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])  # checks signature + exp
    except jwt.ExpiredSignatureError:
        raise AppError("TOKEN_EXPIRED", "Token has expired", 401)
    except jwt.InvalidTokenError:
        raise AppError("BAD_TOKEN", "Invalid token", 401)
    return Caller(name=data["sub"], role=data["role"])


def require_caller(
    settings: Settings = Depends(get_settings_dep),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> Caller:
    """Identify the caller from a Bearer token or an X-API-Key header (401 when unknown)."""
    if authorization and authorization.lower().startswith("bearer "):
        return read_token(settings, authorization[7:].strip())  # JWT path
    if not x_api_key:
        raise AppError("NO_CREDENTIALS", "Send an X-API-Key header or a Bearer token", 401)
    for name, key in settings.api_keys.items():  # check the key against every known caller
        if hmac.compare_digest(x_api_key, key):  # constant-time compare: no timing side-channel
            return Caller(name=name, role=settings.api_roles.get(name, "reader"))  # matched -> identity + role
    raise AppError("BAD_API_KEY", "Invalid API key", 401)  # nothing matched -> 401


def require_role(*allowed: str):
    """Build a dependency that allows only the given roles (403 otherwise)."""

    def checker(caller: Caller = Depends(require_caller)) -> Caller:
        if caller.role not in allowed:
            raise AppError("FORBIDDEN", f"Role '{caller.role}' is not allowed to do this", 403)
        return caller

    return checker


class RateLimiter:
    """Allow at most `limit` calls per caller in a sliding window. In-memory: for learning only."""

    def __init__(self, limit: int, window_seconds: int = 60):
        self.limit, self.window = limit, window_seconds  # settings
        self.hits: dict[str, deque] = defaultdict(deque)  # caller -> recent call times

    def check(self, caller_name: str) -> None:
        cutoff = time.time() - self.window  # oldest time still inside the sliding window
        hits = self.hits[caller_name]  # this caller's recent call timestamps
        while hits and hits[0] <= cutoff:  # forget calls that slid out of the window
            hits.popleft()  # remove the oldest one
        if len(hits) >= self.limit:  # already at the limit within this window
            raise AppError("RATE_LIMITED", "Too many requests", 429)  # reject with 429
        hits.append(time.time())  # record this allowed call
        


def rate_limited(request: Request, caller: Caller = Depends(require_caller)) -> Caller:
    """Dependency: identify the caller, then apply the rate limit."""
    request.app.state.limiter.check(caller.name)  # raises 429 when over the limit
    return caller


def require_role_limited(*allowed: str):
    """Role check plus rate limit (used by most routes)."""

    def checker(caller: Caller = Depends(rate_limited)) -> Caller:
        if caller.role not in allowed:
            raise AppError("FORBIDDEN", f"Role '{caller.role}' is not allowed to do this", 403)
        return caller

    return checker
