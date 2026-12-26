"""Doctor endpoints. Spring equivalent: a @RestController."""

from fastapi import APIRouter

from app.core.database import Db
from app.doctors import service
from app.doctors.models import Doctor
from app.doctors.schemas import DoctorCreate, DoctorOut

router = APIRouter()


@router.post("/doctors", response_model=DoctorOut, status_code=201)
def create_doctor(data: DoctorCreate, db: Db) -> Doctor:
    return service.create_doctor(db, data)


@router.get("/doctors", response_model=list[DoctorOut])
def list_doctors(db: Db) -> list[Doctor]:
    return service.list_doctors(db)
