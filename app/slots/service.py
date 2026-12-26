"""Slot business rules. Spring equivalent: a @Service class."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bookings.models import Booking, BookingStatus
from app.core.database import violated_constraint
from app.core.errors import ConflictError, NotFoundError
from app.doctors.models import Doctor
from app.slots.models import Slot
from app.slots.schemas import SlotCreate


def create_slot(db: Session, doctor_id: int, data: SlotCreate) -> Slot:
    # Lock the doctor's row until commit, so slots for one doctor are added one at a
    # time. The database constraint already blocks overlaps, but without this lock
    # simultaneous requests can deadlock and fail with a 500 instead of a 409.
    if db.get(Doctor, doctor_id, with_for_update=True) is None:
        raise NotFoundError("Doctor not found")
    if data.starts_at <= datetime.now(UTC):
        raise ConflictError("Slot must be in the future")
    slot = Slot(doctor_id=doctor_id, **data.model_dump())
    db.add(slot)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if violated_constraint(exc) in ("ex_slot_no_overlap", "uq_slot_doctor_start"):
            raise ConflictError("This doctor already has a slot at that time") from exc
        raise  # any other broken rule is a bug, so don't hide it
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


def delete_slot(db: Session, slot_id: int) -> None:
    slot = db.get(Slot, slot_id)
    if slot is None:
        raise NotFoundError("Slot not found")

    # We do not check for bookings first, because one could arrive in between. The
    # foreign key from bookings refuses the delete, even for cancelled bookings.
    db.delete(slot)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if violated_constraint(exc) == "bookings_slot_id_fkey":
            raise ConflictError("This slot has bookings") from exc
        raise
