"""Reminder business rules. Spring equivalent: a @Service class."""

import logging
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.bookings.models import Booking
from app.clinics.models import Clinic
from app.core.database import SessionLocal
from app.doctors.models import Doctor
from app.reminders.mailer import send_email
from app.reminders.models import Notification
from app.slots.models import Slot

REMIND_BEFORE = timedelta(hours=24)

logger = logging.getLogger(__name__)


def plan_reminder(db: Session, booking_id: int, starts_at: datetime) -> None:
    """Replace the booking's reminder. The caller commits, so the reminder is saved
    together with the booking or not at all."""
    remove_reminder(db, booking_id)
    send_at = starts_at - REMIND_BEFORE
    if send_at > datetime.now(UTC):  # too late for a reminder otherwise
        db.add(Notification(booking_id=booking_id, send_at=send_at))


def remove_reminder(db: Session, booking_id: int) -> None:
    db.execute(delete(Notification).where(Notification.booking_id == booking_id))


def send_due_reminders() -> int:
    """Send every reminder whose time has come. One failure doesn't stop the rest.
    Returns how many failed."""
    now = datetime.now(UTC)
    query = (
        select(Notification.id)
        .join(Booking, Booking.id == Notification.booking_id)
        .join(Slot, Slot.id == Booking.slot_id)
        .where(
            Notification.sent_at.is_(None),
            Notification.send_at <= now,
            Slot.starts_at > now,  # pointless once the appointment has started
        )
        .order_by(Notification.send_at)
    )
    with SessionLocal() as db:
        due_ids = list(db.scalars(query))

    failed = 0
    for notification_id in due_ids:
        try:
            with SessionLocal() as db:
                send_reminder(db, notification_id)
        except Exception as exc:
            # It stays unsent, so the next round tries it again. We log only the type of
            # error, because the full message can contain the patient's email.
            failed += 1
            logger.error("Reminder %s failed: %s", notification_id, type(exc).__name__)
    return failed


def send_reminder(db: Session, notification_id: int) -> None:
    # Lock the reminder while sending it. Another worker skips a locked one, and a
    # patient who cancels at this moment waits until the email is out.
    query = (
        select(Notification)
        .where(Notification.id == notification_id, Notification.sent_at.is_(None))
        .with_for_update(skip_locked=True)
    )
    notification = db.scalar(query)
    if notification is None:  # sent by another worker, or cancelled just now
        return

    details = db.execute(
        select(
            User.email,
            User.full_name,
            Doctor.name.label("doctor_name"),
            Clinic.name.label("clinic_name"),
            Clinic.timezone,
            Slot.starts_at,
        )
        .select_from(Booking)
        .join(User, User.id == Booking.patient_id)
        .join(Slot, Slot.id == Booking.slot_id)
        .join(Doctor, Doctor.id == Slot.doctor_id)
        .join(Clinic, Clinic.id == Doctor.clinic_id)
        .where(Booking.id == notification.booking_id)
    ).one()
    local_time = details.starts_at.astimezone(ZoneInfo(details.timezone))
    # local_time.day has no leading zero, unlike %d.
    when = f"{local_time:%A} {local_time.day} {local_time:%B %Y at %H:%M}"
    send_email(
        to=details.email,
        subject="Reminder: your appointment",
        text=(
            f"Hello {details.full_name},\n\n"
            f"This is a reminder of your appointment with {details.doctor_name} "
            f"at {details.clinic_name} on {when}.\n"
        ),
    )
    # A crash between sending and this commit means the email is sent again. We accept
    # a rare duplicate, because marking it first could lose the reminder.
    notification.sent_at = datetime.now(UTC)
    db.commit()
    logger.info("Reminder %s sent", notification_id)
