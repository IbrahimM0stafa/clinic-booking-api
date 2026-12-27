"""Booking endpoints. Spring equivalent: a @RestController."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentAdmin, CurrentPatient
from app.bookings import service
from app.bookings.models import Booking
from app.bookings.schemas import (
    BookingCreate,
    BookingDetails,
    BookingEventOut,
    BookingOut,
    ClinicBookingFilters,
    PatientBookingFilters,
    RescheduleRequest,
)
from app.core.database import Db
from app.core.pages import Page

router = APIRouter()


@router.post("/bookings", response_model=BookingOut, status_code=201)
def create_booking(data: BookingCreate, patient: CurrentPatient, db: Db) -> Booking:
    return service.create_booking(db, patient, data)


@router.post("/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: int, patient: CurrentPatient, db: Db) -> Booking:
    return service.cancel_booking(db, patient, booking_id)


@router.post("/bookings/{booking_id}/reschedule", response_model=BookingOut)
def reschedule_booking(
    booking_id: int, data: RescheduleRequest, patient: CurrentPatient, db: Db
) -> Booking:
    return service.reschedule_booking(db, patient, booking_id, data)


@router.get("/bookings/mine")
def list_my_bookings(
    patient: CurrentPatient,
    filters: Annotated[PatientBookingFilters, Query()],
    db: Db,
) -> Page[BookingDetails]:
    return service.list_patient_bookings(db, patient, filters)


@router.get("/bookings")
def list_clinic_bookings(
    admin: CurrentAdmin,
    filters: Annotated[ClinicBookingFilters, Query()],
    db: Db,
) -> Page[BookingDetails]:
    return service.list_clinic_bookings(db, admin, filters)


@router.get("/bookings/{booking_id}/history")
def read_history(booking_id: int, admin: CurrentAdmin, db: Db) -> list[BookingEventOut]:
    return service.list_booking_events(db, admin, booking_id)
