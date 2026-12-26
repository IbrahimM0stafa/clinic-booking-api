"""Doctor request and response shapes. Spring equivalent: DTOs with @Valid rules."""

from pydantic import BaseModel, ConfigDict, Field

from app.auth.schemas import RegisterRequest


class DoctorCreate(BaseModel):
    specialty: str = Field(min_length=1, max_length=100)
    account: RegisterRequest  # the doctor's login


class DoctorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # allows building from a table row

    id: int
    clinic_id: int
    name: str
    specialty: str
