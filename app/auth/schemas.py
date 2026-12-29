"""Account request and response shapes. Spring equivalent: DTOs with @Valid rules."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from app.auth.models import Role

# Saved in lower case, so Ali@example.com and ali@example.com are the same account.
Email = Annotated[EmailStr, AfterValidator(str.lower)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


class RegisterRequest(BaseModel):
    # There is no role here: public registration only creates patients.
    email: Email
    password: Password
    full_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(pattern=r"^\+?[0-9]{8,15}$")


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: Password


class UserOut(BaseModel):
    # There is no password hash here, so it can never be sent to a client.
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    phone: str
    role: Role
    clinic_id: int | None  # only staff have one


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
