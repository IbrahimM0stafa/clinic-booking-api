"""Booking business rules. Spring equivalent: a @Service class."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.bookings.schemas import BookingCreate
from app.core.errors import ConflictError, NotFoundError
from app.slots.models import Slot


def create_booking(db: Session, data: BookingCreate) -> Booking:
    if db.get(Slot, data.slot_id) is None:
        raise NotFoundError("Slot not found")

    # We do not check "is it free?" before saving. Two requests could both see
    # "free" and both save. We try to save and let the unique index decide.
    booking = Booking(**data.model_dump())
    db.add(booking)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("This slot is already booked") from exc
    return booking
