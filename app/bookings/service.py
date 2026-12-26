"""Booking business rules. Spring equivalent: a @Service class."""

from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import User
from app.bookings.models import Booking
from app.bookings.schemas import BookingCreate
from app.core.database import violated_constraint
from app.core.errors import ConflictError, NotFoundError
from app.slots.models import Slot


def create_booking(db: Session, patient: User, data: BookingCreate) -> Booking:
    slot = db.get(Slot, data.slot_id)
    if slot is None:
        raise NotFoundError("Slot not found")
    if slot.starts_at <= datetime.now(UTC):
        raise ConflictError("This slot is in the past")

    # We do not check "is it free?" before saving. Two requests could both see
    # "free" and both save. We try to save and let the unique index decide.
    booking = Booking(slot_id=slot.id, patient_id=patient.id)
    db.add(booking)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        match violated_constraint(exc):
            case "uq_active_booking_per_slot":
                raise ConflictError("This slot is already booked") from exc
            case "bookings_slot_id_fkey":  # the doctor removed the slot just now
                raise NotFoundError("Slot not found") from exc
        raise  # any other broken rule is a bug, so don't hide it
    return booking
