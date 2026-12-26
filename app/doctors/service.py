"""Doctor business rules. Spring equivalent: a @Service class."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.doctors.models import Doctor
from app.doctors.schemas import DoctorCreate


def create_doctor(db: Session, admin: User, data: DoctorCreate) -> Doctor:
    # The clinic comes from the logged-in admin, never from the request.
    doctor = Doctor(clinic_id=admin.clinic_id, **data.model_dump())
    db.add(doctor)
    db.commit()
    return doctor


def list_doctors(db: Session) -> list[Doctor]:
    return list(db.scalars(select(Doctor).order_by(Doctor.id)))
