"""Slot endpoints. Spring equivalent: a @RestController."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentDoctor
from app.core.database import Db
from app.slots import service
from app.slots.models import Slot
from app.slots.schemas import DateRange, ScheduleItem, SlotCreate, SlotOut

router = APIRouter()


@router.post("/slots", response_model=SlotOut, status_code=201)
def create_slot(data: SlotCreate, user: CurrentDoctor, db: Db) -> Slot:
    return service.create_slot(db, user, data)


@router.get("/doctors/{doctor_id}/slots", response_model=list[SlotOut])
def list_free_slots(
    doctor_id: int, dates: Annotated[DateRange, Query()], db: Db
) -> list[Slot]:
    return service.list_free_slots(db, doctor_id, dates)


@router.delete("/slots/{slot_id}", status_code=204)
def delete_slot(slot_id: int, user: CurrentDoctor, db: Db) -> None:
    service.delete_slot(db, user, slot_id)


@router.get("/schedule")
def read_schedule(
    user: CurrentDoctor, dates: Annotated[DateRange, Query()], db: Db
) -> list[ScheduleItem]:
    return service.list_schedule(db, user, dates)
