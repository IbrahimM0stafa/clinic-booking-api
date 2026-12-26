from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

from sqlalchemy import func, select

from app.auth.models import User
from app.bookings.models import Booking, BookingStatus
from app.core.database import SessionLocal
from app.core.errors import ConflictError
from app.doctors.models import Doctor
from app.slots.models import Slot
from app.slots.schemas import SlotCreate
from app.slots.service import create_slot


def test_creating_a_past_slot_returns_409(client, doctor_headers):
    response = client.post(
        "/slots",
        json={
            "starts_at": "2020-01-06T10:00:00+02:00",
            "ends_at": "2020-01-06T10:30:00+02:00",
        },
        headers=doctor_headers,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Slot must be in the future"


def test_past_slot_is_not_listed_as_free(client, past_slot_id):
    response = client.get("/doctors/1/slots")

    assert response.status_code == 200
    assert response.json() == []


def test_overlapping_slot_returns_409(client, slot_id, doctor_headers):
    response = client.post(
        "/slots",
        json={
            "starts_at": "2030-01-06T10:15:00+02:00",
            "ends_at": "2030-01-06T10:45:00+02:00",
        },
        headers=doctor_headers,
    )

    assert response.status_code == 409


def test_back_to_back_slots_are_allowed(client, slot_id, doctor_headers):
    response = client.post(
        "/slots",
        json={
            "starts_at": "2030-01-06T10:30:00+02:00",
            "ends_at": "2030-01-06T11:00:00+02:00",
        },
        headers=doctor_headers,
    )

    assert response.status_code == 201


def test_two_doctors_can_have_slots_at_the_same_time(
    client, slot_id, second_doctor_headers
):
    response = client.post(
        "/slots",
        json={
            "starts_at": "2030-01-06T10:00:00+02:00",
            "ends_at": "2030-01-06T10:30:00+02:00",
        },
        headers=second_doctor_headers,
    )

    assert response.status_code == 201


def test_ten_overlapping_slots_at_once_give_one_slot(doctor_id):
    attempts = 10
    barrier = Barrier(attempts)  # holds every thread until all ten are ready
    first_start = datetime(2030, 1, 6, 10, 0, tzinfo=UTC)

    def try_to_create(minute: int) -> str:
        # Each slot starts one minute later and lasts 30, so they all overlap.
        starts_at = first_start + timedelta(minutes=minute)
        data = SlotCreate(
            starts_at=starts_at, ends_at=starts_at + timedelta(minutes=30)
        )
        with SessionLocal() as db:
            # Loading the user also connects, so all ten start together.
            user = db.get_one(User, db.get_one(Doctor, doctor_id).user_id)
            barrier.wait()
            try:
                create_slot(db, user, data)
                return "created"
            except ConflictError:
                return "refused"

    with ThreadPoolExecutor(max_workers=attempts) as pool:
        results = list(pool.map(try_to_create, range(attempts)))

    assert results.count("created") == 1
    assert results.count("refused") == attempts - 1
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Slot)) == 1


def test_removing_a_free_slot(client, slot_id, doctor_headers):
    response = client.delete(f"/slots/{slot_id}", headers=doctor_headers)

    assert response.status_code == 204
    assert client.get("/doctors/1/slots").json() == []


def test_removing_a_booked_slot_returns_409(
    client, slot_id, patient_headers, doctor_headers
):
    client.post("/bookings", json={"slot_id": slot_id}, headers=patient_headers)

    response = client.delete(f"/slots/{slot_id}", headers=doctor_headers)

    assert response.status_code == 409
    assert response.json()["detail"] == "This slot has bookings"


def test_removing_a_slot_with_a_cancelled_booking_returns_409(
    client, slot_id, patient_id, doctor_headers
):
    # Saved directly, because the API can't cancel a booking yet.
    with SessionLocal() as db:
        db.add(
            Booking(
                slot_id=slot_id,
                patient_id=patient_id,
                status=BookingStatus.CANCELLED.value,
            )
        )
        db.commit()

    response = client.delete(f"/slots/{slot_id}", headers=doctor_headers)

    assert response.status_code == 409


def test_removing_an_unknown_slot_returns_404(client, doctor_headers):
    response = client.delete("/slots/999", headers=doctor_headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "Slot not found"


def test_only_doctors_can_add_or_remove_slots(client, slot_id, admin_headers):
    slot = {
        "starts_at": "2030-01-07T10:00:00+02:00",
        "ends_at": "2030-01-07T10:30:00+02:00",
    }

    assert client.post("/slots", json=slot).status_code == 401
    assert client.post("/slots", json=slot, headers=admin_headers).status_code == 403
    assert client.delete(f"/slots/{slot_id}").status_code == 401
    assert client.delete(f"/slots/{slot_id}", headers=admin_headers).status_code == 403


def test_slot_belongs_to_the_logged_in_doctor(client, second_doctor_headers):
    response = client.post(
        "/slots",
        json={
            "doctor_id": 1,
            "starts_at": "2030-01-06T10:00:00+02:00",
            "ends_at": "2030-01-06T10:30:00+02:00",
        },
        headers=second_doctor_headers,
    )

    assert response.json()["doctor_id"] == 2


def test_doctor_cannot_remove_a_colleagues_slot(client, slot_id, second_doctor_headers):
    response = client.delete(f"/slots/{slot_id}", headers=second_doctor_headers)

    assert response.status_code == 404
    assert len(client.get("/doctors/1/slots").json()) == 1


def test_doctor_cannot_remove_another_clinics_slot(
    client, slot_id, other_clinic_doctor_headers
):
    response = client.delete(f"/slots/{slot_id}", headers=other_clinic_doctor_headers)

    # The same answer as for a slot that doesn't exist, so nothing is revealed.
    assert response.status_code == 404
    assert response.json()["detail"] == "Slot not found"
    assert len(client.get("/doctors/1/slots").json()) == 1
