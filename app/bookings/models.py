"""Booking table. Spring equivalent: an @Entity class."""

import enum
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class BookingStatus(enum.StrEnum):
    BOOKED = "booked"
    CANCELLED = "cancelled"


class BookingEventType(enum.StrEnum):
    BOOKED = "booked"
    MOVED = "moved"
    CANCELLED = "cancelled"


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        # This index is what prevents double-booking. PostgreSQL allows only one
        # row per slot with status 'booked'. Cancelled rows are ignored, so a
        # cancelled slot can be booked again.
        Index(
            "uq_active_booking_per_slot",
            "slot_id",
            unique=True,
            postgresql_where=text("status = 'booked'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    slot_id: Mapped[int] = mapped_column(
        ForeignKey("slots.id", name="bookings_slot_id_fkey")
    )
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20), default=BookingStatus.BOOKED.value)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class BookingEvent(Base):
    """One line in a booking's history. Rows are only added, never changed."""

    __tablename__ = "booking_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"), index=True)
    type: Mapped[str] = mapped_column(String(20))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))  # who did it
    # The booking's slot after the event. These links also stop a slot from being
    # removed after a booking has moved away from it.
    slot_id: Mapped[int] = mapped_column(
        ForeignKey("slots.id", name="booking_events_slot_id_fkey")
    )
    old_slot_id: Mapped[int | None] = mapped_column(  # only when it moved
        ForeignKey("slots.id", name="booking_events_old_slot_id_fkey")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
