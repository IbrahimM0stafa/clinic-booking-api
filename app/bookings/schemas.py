"""Booking request and response shapes. Spring equivalent: DTOs with @Valid rules."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.bookings.models import BookingStatus


class BookingCreate(BaseModel):
    slot_id: int
    patient_name: str = Field(min_length=1, max_length=100)
    patient_phone: str = Field(pattern=r"^\+?[0-9]{8,15}$")


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slot_id: int
    patient_name: str
    patient_phone: str
    status: BookingStatus
    created_at: datetime
