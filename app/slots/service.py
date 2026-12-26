"""Slot business rules. Spring equivalent: a @Service class."""

from datetime import UTC, datetime

from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import User
from app.bookings.models import Booking, BookingStatus
from app.core.database import violated_constraint
from app.core.errors import ConflictError, NotFoundError
from app.doctors.models import Doctor
from app.slots.models import Slot
from app.slots.schemas import ScheduleItem, SlotCreate


def create_slot(db: Session, user: User, data: SlotCreate) -> Slot:
    # Lock the doctor's row until commit, so slots for one doctor are added one at a
    # time. The database constraint already blocks overlaps, but without this lock
    # simultaneous requests can deadlock and fail with a 500 instead of a 409.
    query = select(Doctor).where(Doctor.user_id == user.id).with_for_update()
    doctor = db.scalar(query)
    if doctor is None:
        raise NotFoundError("Doctor not found")
    if data.starts_at <= datetime.now(UTC):
        raise ConflictError("Slot must be in the future")
    slot = Slot(doctor_id=doctor.id, **data.model_dump())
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


def delete_slot(db: Session, user: User, slot_id: int) -> None:
    # Only finds the doctor's own slots. Anyone else's looks like it doesn't exist,
    # so the answer never reveals which slot ids are in use.
    query = (
        select(Slot)
        .join(Doctor, Doctor.id == Slot.doctor_id)
        .where(Slot.id == slot_id, Doctor.user_id == user.id)
    )
    slot = db.scalar(query)
    if slot is None:
        raise NotFoundError("Slot not found")

    # We do not check for bookings first, because one could arrive in between. The
    # foreign key from bookings refuses the delete, even for cancelled bookings.
    db.delete(slot)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if violated_constraint(exc) in (
            "bookings_slot_id_fkey",
            "booking_events_slot_id_fkey",
            "booking_events_old_slot_id_fkey",  # a booking moved away from it
        ):
            raise ConflictError("This slot has bookings") from exc
        raise


def list_schedule(db: Session, user: User) -> list[ScheduleItem]:
    """All of the doctor's slots in order of time, with the patient if booked."""
    # An outer join keeps free slots. "Booked" must be part of the join, not of the
    # where: otherwise slots with only cancelled bookings would disappear.
    is_active_booking = and_(
        Booking.slot_id == Slot.id, Booking.status == BookingStatus.BOOKED.value
    )
    query = (
        select(
            Slot.id.label("slot_id"),
            Slot.starts_at,
            Slot.ends_at,
            Booking.id.label("booking_id"),
            User.full_name.label("patient_name"),
            User.phone.label("patient_phone"),
        )
        .join(Doctor, Doctor.id == Slot.doctor_id)
        .outerjoin(Booking, is_active_booking)
        .outerjoin(User, User.id == Booking.patient_id)
        .where(Doctor.user_id == user.id)
        .order_by(Slot.starts_at)
    )
    return [ScheduleItem.model_validate(row) for row in db.execute(query)]
