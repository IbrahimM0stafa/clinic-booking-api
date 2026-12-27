"""Shared errors and their HTTP responses. Spring equivalent: @ControllerAdvice.

Services raise these errors without knowing about HTTP. main.py registers the
handlers that turn them into status codes.
"""

from datetime import timedelta

from fastapi import Request
from fastapi.responses import JSONResponse


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    pass


class UnauthorizedError(Exception):
    """We don't know who you are."""


class ForbiddenError(Exception):
    """We know who you are, but you may not do this."""


class TooManyRequestsError(Exception):
    def __init__(self, message: str, retry_after: timedelta) -> None:
        super().__init__(message)
        self.retry_after = retry_after


def handle_not_found(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


def handle_conflict(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(exc)})


def handle_unauthorized(request: Request, exc: Exception) -> JSONResponse:
    # The HTTP standard asks for this header on a 401: it says how to log in.
    headers = {"WWW-Authenticate": "Bearer"}
    return JSONResponse(status_code=401, content={"detail": str(exc)}, headers=headers)


def handle_forbidden(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=403, content={"detail": str(exc)})


def handle_too_many_requests(request: Request, exc: Exception) -> JSONResponse:
    # Registered only for this error. The check tells mypy which type it is.
    assert isinstance(exc, TooManyRequestsError)
    headers = {"Retry-After": str(int(exc.retry_after.total_seconds()))}
    return JSONResponse(status_code=429, content={"detail": str(exc)}, headers=headers)


def handle_invalid_value(request: Request, exc: Exception) -> JSONResponse:
    """For values that look fine but don't fit in the database, such as a huge id."""
    return JSONResponse(
        status_code=422, content={"detail": "The request contains an invalid value"}
    )
