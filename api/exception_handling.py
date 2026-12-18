import logging
from typing import Any, Mapping
from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import DBAPIError, IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from core.config import settings
from core.exceptions import (
    AppError,
    BadRequest,
    ConflictError,
    InternalAppError,
)

logger = logging.getLogger(__name__)

# https://www.postgresql.org/docs/current/errcodes-appendix.html
PG_FOREIGN_KEY_VIOLATION = "23503"
PG_UNIQUE_VIOLATION = "23505"
PG_CHECK_VIOLATION = "23514"


def _get_error_response(
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        message: str | None = None,
        details: dict[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> JSONResponse:
    return JSONResponse(
        content={"message": message or "Unknown error", "details": details},
        status_code=status_code,
        headers=headers,
    )


def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    log_msg = f"{request.method} {request.url.path} -> {exc.status_code} {exc.message}"
    if exc.details:
        log_msg += f" | details: {exc.details}"
    if isinstance(exc, InternalAppError) and exc.reason:
        log_msg += f" | reason: {exc.reason}"
    logger.log(
        level=exc.log_level,
        msg=log_msg,
        exc_info=exc if exc.log_level >= settings.logger.traceback_log_level else None,
    )
    return _get_error_response(
        status_code=exc.status_code,
        message=exc.message,
        details=exc.details,
        headers=exc.headers,
    )

async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    # Covers FastAPI's own 404/405 plus any HTTPException still left in code
    level = logging.ERROR if exc.status_code >= 500 else logging.INFO
    logger.log(
        level=level,
        msg=f"{request.method} {request.url.path} -> {exc.status_code} {exc.detail}",
    )
    return _get_error_response(
        status_code=exc.status_code,
        message=str(exc.detail),
        headers=exc.headers,
    )


def _pg_error_info(exc: DBAPIError) -> tuple[str | None, str | None]:
    """Returns (sqlstate, constraint_name) of the underlying Postgres error."""
    sqlstate = getattr(exc.orig, "sqlstate", None)
    # The raw asyncpg exception is chained as the cause of the DBAPI adapter error
    constraint = getattr(getattr(exc.orig, "__cause__", None), "constraint_name", None)
    return sqlstate, constraint


def _map_orm_error(exc: SQLAlchemyError) -> AppError:
    if not isinstance(exc, IntegrityError):
        return InternalAppError(logging_reason=f"{type(exc).__name__}: {exc}")

    sqlstate, constraint = _pg_error_info(exc)
    if sqlstate == PG_UNIQUE_VIOLATION:
        return ConflictError(
            reason=f"Unique constraint violated: {constraint}" if constraint else None
        )
    if sqlstate == PG_FOREIGN_KEY_VIOLATION:
        return BadRequest(
            reason="Referenced resource does not exist",
            suggestion="Check the ids of related resources",
        )
    if sqlstate == PG_CHECK_VIOLATION:
        return BadRequest(
            reason=f"Check constraint violated: {constraint}" if constraint else None
        )
    # NOT NULL violations land here too: DTOs must reject missing fields,
    # so reaching the DB with one is a server-side bug, not a client error
    return InternalAppError(logging_reason=f"Unhandled integrity error ({sqlstate}): {exc}")


def orm_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    return app_error_handler(request, _map_orm_error(exc))

async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    # jsonable_encoder: validator errors keep the raw ValueError in "ctx", which isn't JSON-serializable
    errors = jsonable_encoder(exc.errors())
    logger.info(f"{request.method} {request.url.path} -> 422 Validation failed | errors: {errors}")
    return _get_error_response(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        message="Request validation failed",
        details={"errors": errors},
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    # Note: Starlette re-raises the exception after this response is sent,
    # so uvicorn also logs its own "Exception in ASGI application" traceback
    logger.error(
        msg=f"{request.method} {request.url.path} -> 500 Unhandled {type(exc).__name__}: {exc}",
        exc_info=exc,
    )
    return _get_error_response(
        status_code=InternalAppError.status_code,
        message=InternalAppError.message,
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(SQLAlchemyError, orm_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
