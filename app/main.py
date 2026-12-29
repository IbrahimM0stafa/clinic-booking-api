"""Creates the app. Spring equivalent: the @SpringBootApplication class.

There is no component scan, so every router and error handler is registered here.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import DataError

from app.auth.router import router as auth_router
from app.bookings.router import router as bookings_router
from app.clinics.router import router as clinics_router
from app.core.config import settings
from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    TooManyRequestsError,
    UnauthorizedError,
    handle_conflict,
    handle_forbidden,
    handle_invalid_value,
    handle_not_found,
    handle_too_many_requests,
    handle_unauthorized,
)
from app.doctors.router import router as doctors_router
from app.slots.router import router as slots_router

app = FastAPI(title="Clinic Booking API")

# Browsers block a website from calling an API at another address, unless the API allows
# it. Spring equivalent: a CorsConfigurationSource bean. Middleware is like a Filter.
# Cookies are not allowed, because the login token travels in the Authorization header.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Retry-After"],  # sent when there are too many failed logins
)

app.add_exception_handler(NotFoundError, handle_not_found)
app.add_exception_handler(ConflictError, handle_conflict)
app.add_exception_handler(UnauthorizedError, handle_unauthorized)
app.add_exception_handler(ForbiddenError, handle_forbidden)
app.add_exception_handler(TooManyRequestsError, handle_too_many_requests)
app.add_exception_handler(DataError, handle_invalid_value)

app.include_router(auth_router)
app.include_router(clinics_router)
app.include_router(doctors_router)
app.include_router(slots_router)
app.include_router(bookings_router)
