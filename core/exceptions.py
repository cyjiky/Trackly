import logging

from fastapi import status
from typing import Dict, Mapping


class AppError(Exception):
    """For inheritation only. Do not use as standalone class"""

    status_code: int
    status_code_str: str
    message: str
    log_level: int = logging.ERROR
    headers: Mapping[str, str] | None = None

    def __init__(self, message: str, details: Dict | None = None) -> None:
        self.details = details
        super().__init__(message or self.message)


class InternalAppError(AppError):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    status_code_str = "internal_server_error"
    message = "Internal server error"

    def __init__(self, client_reason: str | None = None, logging_reason: str | None = None):
        self.reason = logging_reason # explits servers's internal state. For logging only
        super().__init__(self.message, {"reason": client_reason} if client_reason else None)


class BadRequest(AppError):
    status_code = status.HTTP_400_BAD_REQUEST
    status_code_str = "bad_request"
    message = "Bad Request"
    log_level = logging.INFO

    def __init__(self, reason: str | None = None, suggestion: str | None = None):
        details = {
            "reason": reason,
            "suggestion": suggestion
        } if reason or suggestion else None
        super().__init__(self.message, details)


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    status_code_str = "not_found"
    message = "Not Found"
    log_level = logging.INFO

    def __init__(self, resource_id: int | None = None, resource: str | None = None):
        details = {
            "resource_id": resource_id,
            "resource": resource
        } if resource_id or resource else None
        super().__init__(self.message, details)


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    status_code_str = "conflict"
    message = "Conflict"
    log_level = logging.INFO

    def __init__(self, reason: str | None = None):
        super().__init__(self.message, {"reason": reason} if reason else None)


class UnauthorizedError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    status_code_str = "unauthorized"
    message = "Unauthorized"
    log_level = logging.INFO

    def __init__(self, reason: str | None = None, invalid_token: bool = False):
        self.headers = {
            "WWW-Authenticate": 'Bearer error="invalid_token"' if invalid_token else "Bearer"
        }
        super().__init__(self.message, {"reason": reason} if reason else None)


class ForbiddenError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    status_code_str = "forbidden"
    message = "Forbidden"
    log_level = logging.INFO

    def __init__(self, reason: str | None = None):
        super().__init__(self.message, {"reason": reason} if reason else None)
