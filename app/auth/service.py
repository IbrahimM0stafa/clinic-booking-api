"""Account business rules. Spring equivalent: a @Service class."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import Role, User
from app.auth.schemas import RegisterRequest
from app.core.database import violated_constraint
from app.core.errors import ConflictError
from app.core.security import hash_password


def register_patient(db: Session, data: RegisterRequest) -> User:
    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        phone=data.phone,
        role=Role.PATIENT.value,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if violated_constraint(exc) == "uq_user_email":
            raise ConflictError("This email is already registered") from exc
        raise
    return user
