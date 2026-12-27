"""Slot request and response shapes. Spring equivalent: DTOs with @Valid rules."""

from datetime import date, datetime
from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, model_validator


class SlotCreate(BaseModel):
    # AwareDatetime rejects times sent without a timezone.
    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def end_must_be_after_start(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        return self


class DateRange(BaseModel):
    """Optional filter. Both days are included, in the clinic's timezone."""

    from_date: date | None = None
    to_date: date | None = None


class SlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    doctor_id: int
    starts_at: datetime
    ends_at: datetime


class ScheduleItem(BaseModel):
    """One slot in a doctor's schedule. The last three are empty if it is free."""

    model_config = ConfigDict(from_attributes=True)

    slot_id: int
    starts_at: datetime
    ends_at: datetime
    booking_id: int | None
    patient_name: str | None
    patient_phone: str | None
