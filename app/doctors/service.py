"""Doctor business rules. Spring equivalent: a @Service class."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import Role, User
from app.auth.service import add_user
from app.doctors.models import Doctor
from app.doctors.schemas import DoctorCreate


def create_doctor(db: Session, admin: User, data: DoctorCreate) -> Doctor:
    """Save the doctor and their login together: either both exist or neither does."""
    # The clinic comes from the logged-in admin, never from the request.
    user = add_user(db, data.account, Role.DOCTOR, clinic_id=admin.clinic_id)
    doctor = Doctor(
        clinic_id=admin.clinic_id,
        user_id=user.id,
        name=user.full_name,
        specialty=data.specialty,
    )
    db.add(doctor)
    db.commit()
    return doctor


def list_doctors(db: Session, specialty: str | None) -> list[Doctor]:
    query = select(Doctor).order_by(Doctor.id)
    if specialty is not None:
        query = query.where(func.lower(Doctor.specialty) == specialty.lower())
    return list(db.scalars(query))
