"""Shared errors and their HTTP responses. Spring equivalent: @ControllerAdvice.

Services raise these errors without knowing about HTTP. main.py registers the
handlers that turn them into status codes.
"""

from fastapi import Request
from fastapi.responses import JSONResponse


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    pass


def handle_not_found(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


def handle_conflict(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(exc)})
