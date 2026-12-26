from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import func, select

from app.auth.models import Role, User
from app.bookings.models import Booking
from app.bookings.schemas import BookingCreate
from app.bookings.service import create_booking
from app.core.database import SessionLocal
from app.core.errors import ConflictError, NotFoundError
from app.core.security import create_access_token
from app.slots.models import Slot

PATIENT = {"patient_name": "Ali", "patient_phone": "+201000000000"}


def test_booking_a_free_slot(client, slot_id, patient_headers):
    response = client.post(
        "/bookings", json={"slot_id": slot_id, **PATIENT}, headers=patient_headers
    )

    assert response.status_code == 201
    assert response.json()["status"] == "booked"


def test_booked_slot_is_no_longer_listed_as_free(client, slot_id, patient_headers):
    assert len(client.get("/doctors/1/slots").json()) == 1

    client.post(
        "/bookings", json={"slot_id": slot_id, **PATIENT}, headers=patient_headers
    )

    assert client.get("/doctors/1/slots").json() == []


def test_booking_a_taken_slot_returns_409(client, slot_id, patient_headers):
    client.post(
        "/bookings", json={"slot_id": slot_id, **PATIENT}, headers=patient_headers
    )

    response = client.post(
        "/bookings", json={"slot_id": slot_id, **PATIENT}, headers=patient_headers
    )

    assert response.status_code == 409


def test_booking_a_past_slot_returns_409(client, past_slot_id, patient_headers):
    response = client.post(
        "/bookings", json={"slot_id": past_slot_id, **PATIENT}, headers=patient_headers
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "This slot is in the past"


def test_booking_without_logging_in_returns_401(client, slot_id):
    response = client.post("/bookings", json={"slot_id": slot_id, **PATIENT})

    assert response.status_code == 401


def test_only_patients_can_book(client, slot_id):
    # Saved directly, because the API can't create staff accounts yet.
    with SessionLocal() as db:
        admin = User(
            email="admin@example.com",
            password_hash="not used",
            full_name="Admin",
            phone="+201000000000",
            role=Role.ADMIN.value,
        )
        db.add(admin)
        db.commit()
        headers = {"Authorization": f"Bearer {create_access_token(admin.id)}"}

    response = client.post(
        "/bookings", json={"slot_id": slot_id, **PATIENT}, headers=headers
    )

    assert response.status_code == 403


def test_unknown_slot_returns_404(client, patient_headers):
    response = client.post(
        "/bookings", json={"slot_id": 999, **PATIENT}, headers=patient_headers
    )

    assert response.status_code == 404


def test_booking_a_slot_removed_at_the_same_moment_is_not_found(client, slot_id):
    with SessionLocal() as db:
        # The session remembers this slot, so create_booking still sees it after
        # the doctor removes it. Only the foreign key notices that it is gone.
        slot = db.get(Slot, slot_id)
        assert slot is not None
        client.delete(f"/slots/{slot_id}")

        with pytest.raises(NotFoundError):
            create_booking(db, BookingCreate(slot_id=slot_id, **PATIENT))


def test_slot_time_without_timezone_is_rejected(client, slot_id):
    response = client.post(
        "/doctors/1/slots",
        json={"starts_at": "2030-01-06T12:00:00", "ends_at": "2030-01-06T12:30:00"},
    )

    assert response.status_code == 422


def test_ten_people_booking_at_once_gives_one_booking(client, slot_id):
    people = 10
    barrier = Barrier(people)  # holds every thread until all ten are ready

    def try_to_book(_: int) -> str:
        with SessionLocal() as db:
            barrier.wait()
            try:
                create_booking(db, BookingCreate(slot_id=slot_id, **PATIENT))
                return "booked"
            except ConflictError:
                return "refused"

    with ThreadPoolExecutor(max_workers=people) as pool:
        results = list(pool.map(try_to_book, range(people)))

    assert results.count("booked") == 1
    assert results.count("refused") == people - 1
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Booking)) == 1
