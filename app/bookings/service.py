"""Booking business rules. Spring equivalent: a @Service class."""

from datetime import UTC, datetime

from sqlalchemy import ColumnElement, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import User
from app.bookings.models import Booking, BookingStatus
from app.bookings.schemas import BookingCreate, BookingDetails, RescheduleRequest
from app.clinics.models import Clinic
from app.core.database import violated_constraint
from app.core.errors import ConflictError, NotFoundError
from app.doctors.models import Doctor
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
    commit_booking(db)
    return booking


def commit_booking(db: Session) -> None:
    """Commit, and turn a broken database rule into the matching error."""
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


def get_active_booking(
    db: Session, patient: User, booking_id: int
) -> tuple[Booking, Slot]:
    """Find a booking that the patient may still change, together with its slot."""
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
    return booking, slot


def cancel_booking(db: Session, patient: User, booking_id: int) -> Booking:
    booking, _ = get_active_booking(db, patient, booking_id)
    # This also frees the slot, because the unique index only counts active bookings.
    booking.status = BookingStatus.CANCELLED.value
    db.commit()
    return booking


def reschedule_booking(
    db: Session, patient: User, booking_id: int, data: RescheduleRequest
) -> Booking:
    booking, old_slot = get_active_booking(db, patient, booking_id)
    new_slot = db.get(Slot, data.slot_id)
    if new_slot is None:
        raise NotFoundError("Slot not found")
    if new_slot.id == old_slot.id:
        raise ConflictError("Your booking is already in this slot")
    if new_slot.doctor_id != old_slot.doctor_id:
        raise ConflictError("Choose a slot with the same doctor")
    if new_slot.starts_at <= datetime.now(UTC):
        raise ConflictError("This slot is in the past")

    # Two patients swapping slots at the same moment would wait for each other, which is
    # a deadlock. Locking the doctor makes moves for one doctor happen one at a time.
    db.get_one(Doctor, old_slot.doctor_id, with_for_update=True)

    # One UPDATE moves the booking. If the new slot is taken, the unique index refuses
    # it and nothing changes, so the patient keeps the original booking.
    booking.slot_id = new_slot.id
    commit_booking(db)
    return booking


def list_patient_bookings(db: Session, patient: User) -> list[BookingDetails]:
    return find_bookings(db, Booking.patient_id == patient.id)


def list_clinic_bookings(db: Session, admin: User) -> list[BookingDetails]:
    # A booking has no clinic of its own. We find it through the doctor.
    return find_bookings(db, Doctor.clinic_id == admin.clinic_id)


def find_bookings(db: Session, allowed: ColumnElement[bool]) -> list[BookingDetails]:
    """List bookings in order of time. Each caller must say which ones are allowed."""
    # One query joins everything, instead of one more query per booking (N+1).
    query = (
        select(
            Booking.id,
            Booking.status,
            Booking.created_at,
            Booking.slot_id,
            Slot.starts_at,
            Slot.ends_at,
            Clinic.name.label("clinic_name"),
            Doctor.name.label("doctor_name"),
            User.full_name.label("patient_name"),
            User.phone.label("patient_phone"),
        )
        .join(Slot, Slot.id == Booking.slot_id)
        .join(Doctor, Doctor.id == Slot.doctor_id)
        .join(Clinic, Clinic.id == Doctor.clinic_id)
        .join(User, User.id == Booking.patient_id)
        .where(allowed)
        .order_by(Slot.starts_at, Booking.id)
    )
    return [BookingDetails.model_validate(row) for row in db.execute(query)]
