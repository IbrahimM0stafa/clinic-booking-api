"""Booking request and response shapes. Spring equivalent: DTOs with @Valid rules."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.bookings.models import BookingEventType, BookingStatus
from app.slots.schemas import DateRange


class BookingCreate(BaseModel):
    # There is no patient here: the booking belongs to whoever is logged in.
    slot_id: int


class RescheduleRequest(BaseModel):
    slot_id: int  # the new slot


class BookingFilters(DateRange):
    """Optional filters for an admin, on top of the dates."""

    doctor_id: int | None = None
    status: BookingStatus | None = None


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slot_id: int
    patient_id: int
    status: BookingStatus
    created_at: datetime


class BookingDetails(BaseModel):
    """A booking with the names and times a person needs to read it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    status: BookingStatus
    created_at: datetime
    slot_id: int
    starts_at: datetime
    ends_at: datetime
    clinic_name: str
    doctor_name: str
    patient_name: str
    patient_phone: str


class BookingEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    type: BookingEventType
    created_at: datetime
    by: str
    starts_at: datetime
    old_starts_at: datetime | None  # only when it moved
