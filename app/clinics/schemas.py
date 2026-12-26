"""Clinic request and response shapes. Spring equivalent: DTOs with @Valid rules."""

from typing import Annotated
from zoneinfo import available_timezones

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.auth.schemas import RegisterRequest


def must_be_a_timezone(value: str) -> str:
    if value not in available_timezones():
        raise ValueError("Unknown timezone. Use a name such as Africa/Cairo")
    return value


class ClinicCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    timezone: Annotated[str, AfterValidator(must_be_a_timezone)]
    admin: RegisterRequest  # the clinic's first admin


class ClinicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    timezone: str
