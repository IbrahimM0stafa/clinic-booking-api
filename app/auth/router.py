"""Account endpoints. Spring equivalent: a @RestController."""

from fastapi import APIRouter

from app.auth import service
from app.auth.models import User
from app.auth.schemas import RegisterRequest, UserOut
from app.core.database import Db

router = APIRouter(prefix="/auth")


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterRequest, db: Db) -> User:
    return service.register_patient(db, data)
