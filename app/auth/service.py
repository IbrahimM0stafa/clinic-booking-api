"""Account business rules. Spring equivalent: a @Service class."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import LoginAttempt, Role, User
from app.auth.schemas import RegisterRequest
from app.core.database import violated_constraint
from app.core.errors import (
    ConflictError,
    ForbiddenError,
    TooManyRequestsError,
    UnauthorizedError,
)
from app.core.security import create_access_token, hash_password, verify_password

# Checked when the email is unknown, so both kinds of failure take the same time.
UNKNOWN_USER_HASH = hash_password("no-real-user-has-this-hash")

MAX_FAILED_LOGINS = 5
LOGIN_BLOCK = timedelta(minutes=15)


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
    email = email.lower()
    count_login_attempt(db, email)
    user = db.scalar(select(User).where(User.email == email))
    password_hash = user.password_hash if user is not None else UNKNOWN_USER_HASH
    password_is_correct = verify_password(password, password_hash)
    if user is None or not password_is_correct:
        raise UnauthorizedError("Wrong email or password")
    # Make the token before the commit. After a commit, SQLAlchemy reloads the user. If
    # the password was changed just now, the old one would then get a working token.
    token = create_access_token(user.id, user.token_version)
    delete_login_attempts(db, LoginAttempt.email == email)  # start again from zero
    db.commit()
    return token


def count_login_attempt(db: Session, email: str) -> None:
    """Save this attempt, or refuse it if the email has too many recent failures."""
    now = datetime.now(UTC)
    delete_login_attempts(db, LoginAttempt.created_at <= now - LOGIN_BLOCK)
    attempt = LoginAttempt(email=email, created_at=now)
    db.add(attempt)
    db.flush()  # gives the attempt its id
    attempt_id = attempt.id
    # Save before counting and before checking the password. If many guesses arrive at
    # once, they then see each other, so no more than the maximum get through.
    db.commit()

    query = select(func.count()).where(
        LoginAttempt.email == email, LoginAttempt.created_at > now - LOGIN_BLOCK
    )
    if (db.scalar(query) or 0) > MAX_FAILED_LOGINS:
        # A refused attempt doesn't count, so trying again doesn't extend the block.
        delete_login_attempts(db, LoginAttempt.id == attempt_id)
        db.commit()
        minutes = int(LOGIN_BLOCK.total_seconds() // 60)
        raise TooManyRequestsError(
            f"Too many attempts. Try again in {minutes} minutes", LOGIN_BLOCK
        )


def delete_login_attempts(db: Session, condition: ColumnElement[bool]) -> None:
    # Skip rows that another request is deleting right now, instead of waiting for it.
    # Two requests waiting for each other would be a deadlock.
    ids = select(LoginAttempt.id).where(condition).with_for_update(skip_locked=True)
    db.execute(
        delete(LoginAttempt)
        .where(LoginAttempt.id.in_(ids))
        .execution_options(synchronize_session=False)
    )


def change_password(
    db: Session, user: User, current_password: str, new_password: str
) -> None:
    # Ask for the current password, so a stolen token is not enough to take over.
    if not verify_password(current_password, user.password_hash):
        raise ForbiddenError("The current password is wrong")
    user.password_hash = hash_password(new_password)
    # Cancels every login, including this one. The database does the adding, so two
    # changes at once can't both end up with the same number.
    user.token_version = User.token_version + 1
    db.commit()
