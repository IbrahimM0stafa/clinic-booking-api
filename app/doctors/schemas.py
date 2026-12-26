"""Doctor request and response shapes. Spring equivalent: DTOs with @Valid rules."""

from pydantic import BaseModel, ConfigDict, Field


class DoctorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    specialty: str = Field(min_length=1, max_length=100)


class DoctorOut(DoctorCreate):
    model_config = ConfigDict(from_attributes=True)  # allows building from a table row

    id: int
    clinic_id: int
