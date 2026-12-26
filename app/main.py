"""HTTP endpoints. Spring equivalent: @RestController plus @ControllerAdvice."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app import models, schemas, services
from app.database import Base, engine, get_db


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Creates missing tables on startup. Replace with Alembic migrations later.
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Clinic Booking API", lifespan=lifespan)

# Depends(get_db) is FastAPI's dependency injection, similar to @Autowired.
Db = Annotated[Session, Depends(get_db)]


@app.exception_handler(services.NotFoundError)
def handle_not_found(request: Request, exc: services.NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(services.ConflictError)
def handle_conflict(request: Request, exc: services.ConflictError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.post("/doctors", response_model=schemas.DoctorOut, status_code=201)
def create_doctor(data: schemas.DoctorCreate, db: Db) -> models.Doctor:
    return services.create_doctor(db, data)


@app.get("/doctors", response_model=list[schemas.DoctorOut])
def list_doctors(db: Db) -> list[models.Doctor]:
    return services.list_doctors(db)


@app.post("/doctors/{doctor_id}/slots", response_model=schemas.SlotOut, status_code=201)
def create_slot(doctor_id: int, data: schemas.SlotCreate, db: Db) -> models.Slot:
    return services.create_slot(db, doctor_id, data)


@app.get("/doctors/{doctor_id}/slots", response_model=list[schemas.SlotOut])
def list_free_slots(doctor_id: int, db: Db) -> list[models.Slot]:
    return services.list_free_slots(db, doctor_id)


@app.post("/bookings", response_model=schemas.BookingOut, status_code=201)
def create_booking(data: schemas.BookingCreate, db: Db) -> models.Booking:
    return services.create_booking(db, data)
