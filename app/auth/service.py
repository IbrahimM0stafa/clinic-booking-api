"""Account business rules. Spring equivalent: a @Service class."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import Role, User
from app.auth.schemas import RegisterRequest
from app.core.database import violated_constraint
from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password

# Checked when the email is unknown, so both kinds of failure take the same time.
UNKNOWN_USER_HASH = hash_password("no-real-user-has-this-hash")


def register_patient(db: Session, data: RegisterRequest) -> User:
    return create_user(db, data, Role.PATIENT)


def create_user(db: Session, data: RegisterRequest, role: Role) -> User:
    """Never let the role come from a public request."""
    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        phone=data.phone,
        role=role.value,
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


def log_in(db: Session, email: str, password: str) -> str:
    """Return an access token. Both failures look the same, so that login can't be
    used to find out who has an account."""
    user = db.scalar(select(User).where(User.email == email.lower()))
    password_hash = user.password_hash if user is not None else UNKNOWN_USER_HASH
    password_is_correct = verify_password(password, password_hash)
    if user is None or not password_is_correct:
        raise UnauthorizedError("Wrong email or password")
    return create_access_token(user.id)
