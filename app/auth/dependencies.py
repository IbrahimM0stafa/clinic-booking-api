"""Finds the logged-in user. Spring equivalent: a JWT filter plus the principal."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from app.auth.models import Role, User
from app.core.database import Db
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import read_access_token

# Reads the "Authorization: Bearer <token>" header and returns 401 if it is missing.
# tokenUrl tells the Authorize button in /docs where to log in.
bearer_token = OAuth2PasswordBearer(tokenUrl="auth/login")


def get_current_user(token: Annotated[str, Depends(bearer_token)], db: Db) -> User:
    data = read_access_token(token)
    user = db.get(User, data.user_id) if data is not None else None
    # A password change raises the user's version, which cancels all older tokens.
    if data is None or user is None or data.token_version != user.token_version:
        raise UnauthorizedError("Please log in again")
    return user


# An endpoint with a CurrentUser parameter is only open to logged-in users.
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(role: Role) -> Callable[[User], User]:
    """Only let users with this role in. Spring equivalent: @PreAuthorize."""

    def check_role(user: CurrentUser) -> User:
        if user.role != role.value:
            raise ForbiddenError("You are not allowed to do this")
        return user

    return check_role


CurrentAdmin = Annotated[User, Depends(require_role(Role.ADMIN))]
CurrentPatient = Annotated[User, Depends(require_role(Role.PATIENT))]
CurrentDoctor = Annotated[User, Depends(require_role(Role.DOCTOR))]
