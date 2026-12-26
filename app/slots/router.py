"""Slot endpoints. Spring equivalent: a @RestController."""

from fastapi import APIRouter

from app.core.database import Db
from app.slots import service
from app.slots.models import Slot
from app.slots.schemas import SlotCreate, SlotOut

router = APIRouter()


@router.post("/doctors/{doctor_id}/slots", response_model=SlotOut, status_code=201)
def create_slot(doctor_id: int, data: SlotCreate, db: Db) -> Slot:
    return service.create_slot(db, doctor_id, data)


@router.get("/doctors/{doctor_id}/slots", response_model=list[SlotOut])
def list_free_slots(doctor_id: int, db: Db) -> list[Slot]:
    return service.list_free_slots(db, doctor_id)


@router.delete("/slots/{slot_id}", status_code=204)
def delete_slot(slot_id: int, db: Db) -> None:
    service.delete_slot(db, slot_id)
