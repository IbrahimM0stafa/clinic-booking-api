"""Account endpoints. Spring equivalent: a @RestController."""

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app.auth import service
from app.auth.dependencies import CurrentUser
from app.auth.models import User
from app.auth.schemas import ChangePasswordRequest, RegisterRequest, TokenOut, UserOut
from app.core.database import Db

router = APIRouter(prefix="/auth")


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterRequest, db: Db) -> User:
    return service.register_patient(db, data)


@router.post("/login")
def log_in(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Db) -> TokenOut:
    # The OAuth2 standard calls the field "username". We use the email for it.
    token = service.log_in(db, email=form.username, password=form.password)
    return TokenOut(access_token=token)


@router.get("/me", response_model=UserOut)
def read_me(user: CurrentUser) -> User:
    return user


@router.post("/change-password", status_code=204)
def change_password(data: ChangePasswordRequest, user: CurrentUser, db: Db) -> None:
    service.change_password(db, user, data.current_password, data.new_password)
