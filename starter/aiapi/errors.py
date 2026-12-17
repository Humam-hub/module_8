"""One error shape for the whole API: {"error": {"code", "message", "request_id"}}."""
import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("api")  # the logger used across the app


class AppError(Exception):
    """Raise this from services. A handler below turns it into a JSON response."""

    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)  # keep the normal Exception behaviour
        self.code, self.message, self.status = code, message, status  # remember the details


def error_response(request: Request, status: int, code: str, message: str) -> JSONResponse:
    """Build the standard error JSON, including the request id from the middleware."""
    rid = getattr(request.state, "request_id", None)  # set by the middleware (may be missing)
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "request_id": rid}})


def install_error_handlers(app: FastAPI) -> None:
    """Attach handlers so every failure looks the same to clients."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):  # our own errors
        return error_response(request, exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError):  # bad input -> 422
        first = exc.errors()[0] if exc.errors() else {}  # show only the first problem
        where = ".".join(str(p) for p in first.get("loc", []) if p != "body")  # e.g. "text"
        return error_response(request, 422, "VALIDATION_ERROR", f"{where}: {first.get('msg', 'invalid input')}")

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(request: Request, exc: StarletteHTTPException):  # 404 for unknown URLs, etc.
        return error_response(request, exc.status_code, f"HTTP_{exc.status_code}", str(exc.detail))

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception):  # our bugs -> safe 500
        log.exception("unhandled error")  # details only in the log, never in the response
        return error_response(request, 500, "INTERNAL_ERROR", "Something went wrong on our side.")
