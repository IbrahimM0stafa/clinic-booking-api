from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import func, select

from app.auth.models import User
from app.bookings.models import Booking
from app.bookings.schemas import BookingCreate
from app.bookings.service import create_booking
from app.core.database import SessionLocal
from app.core.errors import ConflictError, NotFoundError
from app.slots.models import Slot


def test_booking_a_free_slot(client, slot_id, patient_id, patient_headers):
    response = client.post(
        "/bookings", json={"slot_id": slot_id}, headers=patient_headers
    )

    assert response.status_code == 201
    assert response.json()["status"] == "booked"
    assert response.json()["patient_id"] == patient_id


def test_patient_cannot_book_for_someone_else(
    client, slot_id, patient_id, patient_headers
):
    response = client.post(
        "/bookings",
        json={"slot_id": slot_id, "patient_id": 999},
        headers=patient_headers,
    )

    assert response.json()["patient_id"] == patient_id


def test_booked_slot_is_no_longer_listed_as_free(client, slot_id, patient_headers):
    assert len(client.get("/doctors/1/slots").json()) == 1

    client.post("/bookings", json={"slot_id": slot_id}, headers=patient_headers)

    assert client.get("/doctors/1/slots").json() == []


def test_booking_a_taken_slot_returns_409(client, slot_id, patient_headers):
    client.post("/bookings", json={"slot_id": slot_id}, headers=patient_headers)

    response = client.post(
        "/bookings", json={"slot_id": slot_id}, headers=patient_headers
    )

    assert response.status_code == 409


def test_booking_a_past_slot_returns_409(client, past_slot_id, patient_headers):
    response = client.post(
        "/bookings", json={"slot_id": past_slot_id}, headers=patient_headers
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "This slot is in the past"


def test_booking_without_logging_in_returns_401(client, slot_id):
    response = client.post("/bookings", json={"slot_id": slot_id})

    assert response.status_code == 401


def test_only_patients_can_book(client, slot_id, admin_headers):
    response = client.post(
        "/bookings", json={"slot_id": slot_id}, headers=admin_headers
    )

    assert response.status_code == 403


def test_unknown_slot_returns_404(client, patient_headers):
    response = client.post("/bookings", json={"slot_id": 999}, headers=patient_headers)

    assert response.status_code == 404


def test_booking_a_slot_removed_at_the_same_moment_is_not_found(
    client, slot_id, patient_id, doctor_headers
):
    with SessionLocal() as db:
        # The session remembers this slot, so create_booking still sees it after
        # the doctor removes it. Only the foreign key notices that it is gone.
        slot = db.get(Slot, slot_id)
        patient = db.get(User, patient_id)
        assert slot is not None and patient is not None
        client.delete(f"/slots/{slot_id}", headers=doctor_headers)

        with pytest.raises(NotFoundError):
            create_booking(db, patient, BookingCreate(slot_id=slot_id))


def test_slot_time_without_timezone_is_rejected(client, slot_id, doctor_headers):
    response = client.post(
        "/slots",
        json={"starts_at": "2030-01-06T12:00:00", "ends_at": "2030-01-06T12:30:00"},
        headers=doctor_headers,
    )

    assert response.status_code == 422


def test_ten_people_booking_at_once_gives_one_booking(slot_id, ten_patient_ids):
    people = 10
    barrier = Barrier(people)  # holds every thread until all ten are ready

    def try_to_book(patient_id: int) -> str:
        with SessionLocal() as db:
            patient = db.get(User, patient_id)
            assert patient is not None
            barrier.wait()
            try:
                create_booking(db, patient, BookingCreate(slot_id=slot_id))
                return "booked"
            except ConflictError:
                return "refused"

    with ThreadPoolExecutor(max_workers=people) as pool:
        results = list(pool.map(try_to_book, ten_patient_ids))

    assert results.count("booked") == 1
    assert results.count("refused") == people - 1
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Booking)) == 1
