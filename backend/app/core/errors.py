"""Uniform error responses. Clients never receive stack traces (report §4.3, §4.7)."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("visionsign.errors")


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class NotFound(AppError):
    def __init__(self, message: str = "Resource not found"):
        super().__init__(404, "not_found", message)


class Conflict(AppError):
    def __init__(self, message: str):
        super().__init__(409, "conflict", message)


class BadRequest(AppError):
    def __init__(self, message: str, code: str = "bad_request"):
        super().__init__(400, code, message)


class Unauthorized(AppError):
    def __init__(self, message: str = "Not authenticated"):
        super().__init__(401, "unauthorized", message)


class Forbidden(AppError):
    def __init__(self, message: str = "Not allowed", code: str = "forbidden"):
        super().__init__(403, code, message)


def _body(code: str, message: str, details=None) -> dict:
    body = {"error": code, "message": message}
    if details:
        body["details"] = details
    return body


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(_body(exc.code, exc.message), status_code=exc.status_code, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        details = []
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
            details.append({"field": ".".join(loc) or None, "message": err.get("msg", "Invalid value")})
        return JSONResponse(_body("validation_error", "Invalid request data", details), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        code = {401: "unauthorized", 403: "forbidden", 404: "not_found", 405: "method_not_allowed"}.get(
            exc.status_code, "http_error"
        )
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return JSONResponse(_body(code, message), status_code=exc.status_code, headers=getattr(exc, "headers", None))

    @app.exception_handler(SQLAlchemyError)
    async def _db(_: Request, exc: SQLAlchemyError):
        log.exception("Database error: %s", exc)
        return JSONResponse(_body("database_error", "A database error occurred"), status_code=500)

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        log.exception("Unhandled error: %s", exc)
        return JSONResponse(_body("internal_error", "Something went wrong. Please try again."), status_code=500)
