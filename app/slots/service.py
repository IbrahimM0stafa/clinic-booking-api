"""Slot business rules. Spring equivalent: a @Service class."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bookings.models import Booking, BookingStatus
from app.core.errors import ConflictError, NotFoundError
from app.doctors.models import Doctor
from app.slots.models import Slot
from app.slots.schemas import SlotCreate


def create_slot(db: Session, doctor_id: int, data: SlotCreate) -> Slot:
    if db.get(Doctor, doctor_id) is None:
        raise NotFoundError("Doctor not found")
    if data.starts_at <= datetime.now(UTC):
        raise ConflictError("Slot must be in the future")
    slot = Slot(doctor_id=doctor_id, **data.model_dump())
    db.add(slot)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("This doctor already has a slot at that time") from exc
    return slot


def list_free_slots(db: Session, doctor_id: int) -> list[Slot]:
    if db.get(Doctor, doctor_id) is None:
        raise NotFoundError("Doctor not found")
    is_booked = (
        select(Booking.id)
        .where(Booking.slot_id == Slot.id, Booking.status == BookingStatus.BOOKED.value)
        .exists()
    )
    query = (
        select(Slot)
        .where(
            Slot.doctor_id == doctor_id,
            Slot.starts_at > datetime.now(UTC),
            ~is_booked,
        )
        .order_by(Slot.starts_at)
    )
    return list(db.scalars(query))
