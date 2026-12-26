"""Request and response shapes. Spring equivalent: DTOs with @Valid rules."""

from datetime import datetime
from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.models import BookingStatus


class DoctorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    specialty: str = Field(min_length=1, max_length=100)


class DoctorOut(DoctorCreate):
    model_config = ConfigDict(from_attributes=True)  # allows building from a table row

    id: int


class SlotCreate(BaseModel):
    # AwareDatetime rejects times sent without a timezone.
    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def end_must_be_after_start(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        return self


class SlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    doctor_id: int
    starts_at: datetime
    ends_at: datetime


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
