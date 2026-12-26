"""Business rules. Spring equivalent: @Service classes.

Nothing here knows about HTTP. Functions raise plain Python errors, and main.py
turns those into status codes.
"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Booking, BookingStatus, Doctor, Slot
from app.schemas import BookingCreate, DoctorCreate, SlotCreate


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    pass


def create_doctor(db: Session, data: DoctorCreate) -> Doctor:
    doctor = Doctor(**data.model_dump())
    db.add(doctor)
    db.commit()
    return doctor


def list_doctors(db: Session) -> list[Doctor]:
    return list(db.scalars(select(Doctor).order_by(Doctor.id)))


def create_slot(db: Session, doctor_id: int, data: SlotCreate) -> Slot:
    if db.get(Doctor, doctor_id) is None:
        raise NotFoundError("Doctor not found")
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
        .where(Slot.doctor_id == doctor_id, ~is_booked)
        .order_by(Slot.starts_at)
    )
    return list(db.scalars(query))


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
