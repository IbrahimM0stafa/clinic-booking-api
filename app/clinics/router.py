"""Clinic endpoints. Spring equivalent: a @RestController."""

from fastapi import APIRouter, Depends

from app.auth.dependencies import require_role
from app.auth.models import Role
from app.clinics import service
from app.clinics.models import Clinic
from app.clinics.schemas import ClinicCreate, ClinicOut
from app.core.database import Db
from app.doctors.models import Doctor
from app.doctors.schemas import DoctorOut

router = APIRouter(prefix="/clinics")


@router.post(
    "",
    response_model=ClinicOut,
    status_code=201,
    dependencies=[Depends(require_role(Role.PLATFORM_OWNER))],
)
def create_clinic(data: ClinicCreate, db: Db) -> Clinic:
    return service.create_clinic(db, data)


@router.get("", response_model=list[ClinicOut])
def list_clinics(db: Db) -> list[Clinic]:
    return service.list_clinics(db)


@router.get("/{clinic_id}/doctors", response_model=list[DoctorOut])
def list_clinic_doctors(clinic_id: int, db: Db) -> list[Doctor]:
    return service.list_clinic_doctors(db, clinic_id)
