"""Booking endpoints. Spring equivalent: a @RestController."""

from fastapi import APIRouter

from app.auth.dependencies import CurrentPatient
from app.bookings import service
from app.bookings.models import Booking
from app.bookings.schemas import BookingCreate, BookingOut
from app.core.database import Db

router = APIRouter()


@router.post("/bookings", response_model=BookingOut, status_code=201)
def create_booking(data: BookingCreate, patient: CurrentPatient, db: Db) -> Booking:
    return service.create_booking(db, patient, data)
