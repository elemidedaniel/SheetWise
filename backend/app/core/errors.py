"""Application errors and the handlers that turn them into safe JSON responses."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("sheetwise")


class AppError(Exception):
    """An error whose message is safe to show to users."""

    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None, details=None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        self.details = details


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class AuthError(AppError):
    status_code = 401
    code = "unauthorized"


class FileValidationError(AppError):
    status_code = 422
    code = "invalid_file"


class AnalysisError(AppError):
    status_code = 422
    code = "analysis_error"


class AIUnavailableError(AppError):
    status_code = 503
    code = "ai_unavailable"


class RateLimitError(AppError):
    status_code = 429
    code = "rate_limited"


def _body(code: str, message: str, details=None) -> dict:
    body = {"error": {"code": code, "message": message}}
    if details is not None:
        body["error"]["details"] = details
    return body


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=_body(exc.code, exc.message, exc.details))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_request: Request, exc: StarletteHTTPException):
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(status_code=exc.status_code, content=_body("http_error", message), headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_request: Request, exc: RequestValidationError):
        details = []
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
            msg = err.get("msg", "Invalid value")
            if msg.startswith("Value error, "):
                msg = msg[len("Value error, "):]
            details.append({"field": ".".join(loc), "message": msg})
        first = details[0]["message"] if details else "Invalid request."
        return JSONResponse(status_code=422, content=_body("validation_error", first, details))

    @app.exception_handler(ValidationError)
    async def _model_error(_request: Request, exc: ValidationError):
        errs = exc.errors()
        msg = errs[0].get("msg", "Invalid value") if errs else "Invalid value"
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        return JSONResponse(status_code=422, content=_body("validation_error", msg))

    @app.exception_handler(OperationalError)
    async def _db_error(_request: Request, exc: OperationalError):
        logger.error("Database error: %s", exc.__class__.__name__)
        return JSONResponse(
            status_code=503,
            content=_body("database_unavailable", "The database is not reachable right now. Try again shortly."),
        )

    @app.exception_handler(Exception)
    async def _unhandled(_request: Request, exc: Exception):
        logger.exception("Unhandled error")
        return JSONResponse(status_code=500, content=_body("internal_error", "Something went wrong on our side."))
