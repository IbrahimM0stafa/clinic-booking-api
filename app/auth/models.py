"""User table. Spring equivalent: an @Entity class."""

import enum
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.clinics.models import Clinic
from app.core.database import Base


class Role(enum.StrEnum):
    PLATFORM_OWNER = "platform_owner"
    ADMIN = "admin"
    DOCTOR = "doctor"
    PATIENT = "patient"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_user_email"),
        # Staff must have a clinic. Patients and platform owners must not.
        CheckConstraint(
            "(role IN ('admin', 'doctor')) = (clinic_id IS NOT NULL)",
            name="ck_user_clinic_matches_role",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254))  # always saved in lower case
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(20))
    role: Mapped[str] = mapped_column(String(20))
    clinic_id: Mapped[int | None] = mapped_column(ForeignKey(Clinic.id))
    # Every token carries this number. Raising it cancels all the user's tokens.
    token_version: Mapped[int] = mapped_column(server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class LoginAttempt(Base):
    """A recent login that failed, or is being checked right now."""

    __tablename__ = "login_attempts"
    __table_args__ = (
        Index("ix_login_attempt_email", "email"),
        Index("ix_login_attempt_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Not a foreign key to users, because unknown emails are counted too.
    email: Mapped[str] = mapped_column(String(254))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
