"""Clinic business rules. Spring equivalent: a @Service class."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import Role
from app.auth.service import add_user
from app.clinics.models import Clinic
from app.clinics.schemas import ClinicCreate
from app.core.errors import NotFoundError
from app.doctors.models import Doctor


def create_clinic(db: Session, data: ClinicCreate) -> Clinic:
    """Save the clinic and its admin together: either both exist or neither does."""
    clinic = Clinic(name=data.name, timezone=data.timezone)
    db.add(clinic)
    db.flush()  # sends the INSERT, so clinic.id is known, but does not commit
    add_user(db, data.admin, Role.ADMIN, clinic_id=clinic.id)
    db.commit()
    return clinic


def list_clinics(db: Session) -> list[Clinic]:
    return list(db.scalars(select(Clinic).order_by(Clinic.id)))


def list_clinic_doctors(db: Session, clinic_id: int) -> list[Doctor]:
    if db.get(Clinic, clinic_id) is None:
        raise NotFoundError("Clinic not found")
    query = select(Doctor).where(Doctor.clinic_id == clinic_id).order_by(Doctor.id)
    return list(db.scalars(query))
