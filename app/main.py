"""Creates the app. Spring equivalent: the @SpringBootApplication class.

There is no component scan, so every router and error handler is registered here.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.bookings.router import router as bookings_router
from app.core.database import Base, engine
from app.core.errors import (
    ConflictError,
    NotFoundError,
    handle_conflict,
    handle_not_found,
)
from app.doctors.router import router as doctors_router
from app.slots.router import router as slots_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Creates missing tables on startup. Replace with Alembic migrations later.
    # It only knows the tables whose models were imported, here through the routers.
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Clinic Booking API", lifespan=lifespan)

app.add_exception_handler(NotFoundError, handle_not_found)
app.add_exception_handler(ConflictError, handle_conflict)

app.include_router(doctors_router)
app.include_router(slots_router)
app.include_router(bookings_router)
