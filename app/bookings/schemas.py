"""Booking request and response shapes. Spring equivalent: DTOs with @Valid rules."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.bookings.models import BookingStatus


class BookingCreate(BaseModel):
    # There is no patient here: the booking belongs to whoever is logged in.
    slot_id: int


class RescheduleRequest(BaseModel):
    slot_id: int  # the new slot


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slot_id: int
    patient_id: int
    status: BookingStatus
    created_at: datetime
