"""Booking business rules. Spring equivalent: a @Service class."""

from datetime import UTC, datetime

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.auth.models import User
from app.bookings.models import Booking, BookingEvent, BookingEventType, BookingStatus
from app.bookings.schemas import (
    BookingCreate,
    BookingDetails,
    BookingEventOut,
    ClinicBookingFilters,
    PatientBookingFilters,
    RescheduleRequest,
)
from app.clinics.models import Clinic
from app.core.database import violated_constraint
from app.core.errors import ConflictError, NotFoundError
from app.core.pages import Page
from app.doctors.models import Doctor
from app.reminders.service import plan_reminder, remove_reminder
from app.slots.models import Slot
from app.slots.service import date_filters

SLOT_NOT_FOUND = "Slot not found"


def create_booking(db: Session, patient: User, data: BookingCreate) -> Booking:
    slot = db.get(Slot, data.slot_id)
    if slot is None:
        raise NotFoundError(SLOT_NOT_FOUND)
    if slot.starts_at <= datetime.now(UTC):
        raise ConflictError("This slot is in the past")

    # We do not check "is it free?" before saving. Two requests could both see
    # "free" and both save. We try to save and let the unique index decide.
    booking = Booking(slot_id=slot.id, patient_id=patient.id)
    db.add(booking)
    save_with_event(db, booking, BookingEventType.BOOKED, patient)
    return booking


def save_with_event(
    db: Session,
    booking: Booking,
    event_type: BookingEventType,
    user: User,
    old_slot_id: int | None = None,
) -> None:
    """Save a change, its history and its reminder together: all of them or none.
    A broken database rule becomes the matching error."""
    try:
        db.flush()  # saves the booking first, so a new one gets its id
        event = BookingEvent(
            booking_id=booking.id,
            type=event_type.value,
            user_id=user.id,
            slot_id=booking.slot_id,
            old_slot_id=old_slot_id,
        )
        db.add(event)
        if booking.status == BookingStatus.CANCELLED.value:
            remove_reminder(db, booking.id)
        else:
            slot = db.get_one(Slot, booking.slot_id)
            plan_reminder(db, booking.id, slot.starts_at)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        match violated_constraint(exc):
            case "uq_active_booking_per_slot":
                raise ConflictError("This slot is already booked") from exc
            case "bookings_slot_id_fkey":  # the doctor removed the slot just now
                raise NotFoundError(SLOT_NOT_FOUND) from exc
        raise  # any other broken rule is a bug, so don't hide it


def get_active_booking(
    db: Session, patient: User, booking_id: int
) -> tuple[Booking, Slot]:
    """Find a booking that the patient may still change, together with its slot."""
    # Only finds the patient's own bookings. The lock makes simultaneous requests for
    # one booking wait for each other, so each one sees the latest status.
    # key_share makes it a lighter lock that still allows foreign key checks. Without
    # it, a doctor removing the slot at the same moment causes a deadlock.
    query = (
        select(Booking)
        .where(Booking.id == booking_id, Booking.patient_id == patient.id)
        .with_for_update(key_share=True)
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
    save_with_event(db, booking, BookingEventType.CANCELLED, patient)
    return booking


def reschedule_booking(
    db: Session, patient: User, booking_id: int, data: RescheduleRequest
) -> Booking:
    booking, old_slot = get_active_booking(db, patient, booking_id)
    new_slot = db.get(Slot, data.slot_id)
    if new_slot is None:
        raise NotFoundError(SLOT_NOT_FOUND)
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
    save_with_event(db, booking, BookingEventType.MOVED, patient, old_slot.id)
    return booking


def list_patient_bookings(
    db: Session, patient: User, wanted: PatientBookingFilters
) -> Page[BookingDetails]:
    return find_bookings(db, [Booking.patient_id == patient.id], wanted)


def list_clinic_bookings(
    db: Session, admin: User, wanted: ClinicBookingFilters
) -> Page[BookingDetails]:
    # A booking has no clinic of its own. We find it through the doctor. This always
    # applies, so the other filters can only narrow the list.
    filters = [Doctor.clinic_id == admin.clinic_id]
    if wanted.doctor_id is not None:
        filters.append(Doctor.id == wanted.doctor_id)
    return find_bookings(db, filters, wanted)


def find_bookings(
    db: Session, filters: list[ColumnElement[bool]], wanted: PatientBookingFilters
) -> Page[BookingDetails]:
    """One page of bookings in order of time, and how many there are in total.
    Each caller must say which bookings are allowed."""
    filters = [*filters, *date_filters(wanted)]
    if wanted.status is not None:
        filters = [*filters, Booking.status == wanted.status.value]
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
            Clinic.timezone.label("clinic_timezone"),
            Doctor.id.label("doctor_id"),
            Doctor.name.label("doctor_name"),
            User.full_name.label("patient_name"),
            User.phone.label("patient_phone"),
        )
        .join(Slot, Slot.id == Booking.slot_id)
        .join(Doctor, Doctor.id == Slot.doctor_id)
        .join(Clinic, Clinic.id == Doctor.clinic_id)
        .join(User, User.id == Booking.patient_id)
        .where(*filters)
    )
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    # The id settles the order of bookings at the same time. Without it, a booking
    # could appear on two pages, or on none.
    page = (
        query.order_by(Slot.starts_at, Booking.id)
        .limit(wanted.limit)
        .offset(wanted.offset)
    )
    items = [BookingDetails.model_validate(row) for row in db.execute(page)]
    return Page(items=items, total=total)


def list_booking_events(
    db: Session, admin: User, booking_id: int
) -> list[BookingEventOut]:
    old_slot = aliased(Slot)  # the slots table a second time, for the old slot
    query = (
        select(
            BookingEvent.type,
            BookingEvent.created_at,
            User.full_name.label("by"),
            Slot.starts_at,
            old_slot.starts_at.label("old_starts_at"),
        )
        .join(User, User.id == BookingEvent.user_id)
        .join(Slot, Slot.id == BookingEvent.slot_id)
        .join(Doctor, Doctor.id == Slot.doctor_id)
        .outerjoin(old_slot, old_slot.id == BookingEvent.old_slot_id)
        .where(
            BookingEvent.booking_id == booking_id,
            Doctor.clinic_id == admin.clinic_id,
        )
        .order_by(BookingEvent.id)
    )
    events = [BookingEventOut.model_validate(row) for row in db.execute(query)]
    # Every booking has at least one event, so none means it isn't in this clinic.
    if not events:
        raise NotFoundError("Booking not found")
    return events
