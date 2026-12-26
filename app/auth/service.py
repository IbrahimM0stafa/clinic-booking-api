"""Account business rules. Spring equivalent: a @Service class."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import Role, User
from app.auth.schemas import RegisterRequest
from app.core.database import violated_constraint
from app.core.errors import ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password

# Checked when the email is unknown, so both kinds of failure take the same time.
UNKNOWN_USER_HASH = hash_password("no-real-user-has-this-hash")


def register_patient(db: Session, data: RegisterRequest) -> User:
    user = add_user(db, data, Role.PATIENT)
    db.commit()
    return user


def add_user(
    db: Session, data: RegisterRequest, role: Role, clinic_id: int | None = None
) -> User:
    """Add a user without committing, so callers can save other rows with it.
    Never let the role or the clinic come from the request."""
    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        phone=data.phone,
        role=role.value,
        clinic_id=clinic_id,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if violated_constraint(exc) == "uq_user_email":
            raise ConflictError("This email is already registered") from exc
        raise
    return user


def log_in(db: Session, email: str, password: str) -> str:
    """Return an access token. Both failures look the same, so that login can't be
    used to find out who has an account."""
    user = db.scalar(select(User).where(User.email == email.lower()))
    password_hash = user.password_hash if user is not None else UNKNOWN_USER_HASH
    password_is_correct = verify_password(password, password_hash)
    if user is None or not password_is_correct:
        raise UnauthorizedError("Wrong email or password")
    return create_access_token(user.id)


def change_password(
    db: Session, user: User, current_password: str, new_password: str
) -> None:
    # Ask for the current password, so a stolen token is not enough to take over.
    if not verify_password(current_password, user.password_hash):
        raise ForbiddenError("The current password is wrong")
    user.password_hash = hash_password(new_password)
    db.commit()
