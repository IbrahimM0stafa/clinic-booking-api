"""Booking business rules. Spring equivalent: a @Service class."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import User
from app.bookings.models import Booking, BookingStatus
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


def cancel_booking(db: Session, patient: User, booking_id: int) -> Booking:
    # Only finds the patient's own bookings. The lock makes simultaneous requests for
    # one booking wait for each other, so each one sees the latest status.
    query = (
        select(Booking)
        .where(Booking.id == booking_id, Booking.patient_id == patient.id)
        .with_for_update()
    )
    booking = db.scalar(query)
    if booking is None:
        raise NotFoundError("Booking not found")
    if booking.status == BookingStatus.CANCELLED.value:
        raise ConflictError("This booking is already cancelled")

    slot = db.get_one(Slot, booking.slot_id)
    if slot.starts_at <= datetime.now(UTC):
        raise ConflictError("This appointment has already started")

    # This also frees the slot, because the unique index only counts active bookings.
    booking.status = BookingStatus.CANCELLED.value
    db.commit()
    return booking
