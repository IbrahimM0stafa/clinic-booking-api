from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

from sqlalchemy import func, select

from app.bookings.models import Booking, BookingStatus
from app.core.database import SessionLocal
from app.core.errors import ConflictError
from app.slots.models import Slot
from app.slots.schemas import SlotCreate
from app.slots.service import create_slot

PATIENT = {"patient_name": "Ali", "patient_phone": "+201000000000"}


def test_creating_a_past_slot_returns_409(client, admin_headers):
    doctor = client.post(
        "/doctors",
        json={"name": "Dr. Mona", "specialty": "Dentist"},
        headers=admin_headers,
    )

    response = client.post(
        f"/doctors/{doctor.json()['id']}/slots",
        json={
            "starts_at": "2020-01-06T10:00:00+02:00",
            "ends_at": "2020-01-06T10:30:00+02:00",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Slot must be in the future"


def test_past_slot_is_not_listed_as_free(client, past_slot_id):
    response = client.get("/doctors/1/slots")

    assert response.status_code == 200
    assert response.json() == []


# The slot_id fixture gives doctor 1 a slot from 10:00 to 10:30.
def test_overlapping_slot_returns_409(client, slot_id):
    response = client.post(
        "/doctors/1/slots",
        json={
            "starts_at": "2030-01-06T10:15:00+02:00",
            "ends_at": "2030-01-06T10:45:00+02:00",
        },
    )

    assert response.status_code == 409


def test_back_to_back_slots_are_allowed(client, slot_id):
    response = client.post(
        "/doctors/1/slots",
        json={
            "starts_at": "2030-01-06T10:30:00+02:00",
            "ends_at": "2030-01-06T11:00:00+02:00",
        },
    )

    assert response.status_code == 201


def test_two_doctors_can_have_slots_at_the_same_time(client, slot_id, admin_headers):
    client.post(
        "/doctors",
        json={"name": "Dr. Omar", "specialty": "Dentist"},
        headers=admin_headers,
    )

    response = client.post(
        "/doctors/2/slots",
        json={
            "starts_at": "2030-01-06T10:00:00+02:00",
            "ends_at": "2030-01-06T10:30:00+02:00",
        },
    )

    assert response.status_code == 201


def test_ten_overlapping_slots_at_once_give_one_slot(client, admin_headers):
    client.post(
        "/doctors",
        json={"name": "Dr. Mona", "specialty": "Dentist"},
        headers=admin_headers,
    )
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
            db.connection()  # connect first, so all ten start together
            barrier.wait()
            try:
                create_slot(db, 1, data)
                return "created"
            except ConflictError:
                return "refused"

    with ThreadPoolExecutor(max_workers=attempts) as pool:
        results = list(pool.map(try_to_create, range(attempts)))

    assert results.count("created") == 1
    assert results.count("refused") == attempts - 1
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Slot)) == 1


def test_removing_a_free_slot(client, slot_id):
    response = client.delete(f"/slots/{slot_id}")

    assert response.status_code == 204
    assert client.get("/doctors/1/slots").json() == []


def test_removing_a_booked_slot_returns_409(client, slot_id, patient_headers):
    client.post(
        "/bookings", json={"slot_id": slot_id, **PATIENT}, headers=patient_headers
    )

    response = client.delete(f"/slots/{slot_id}")

    assert response.status_code == 409
    assert response.json()["detail"] == "This slot has bookings"


def test_removing_a_slot_with_a_cancelled_booking_returns_409(client, slot_id):
    # Saved directly, because the API can't cancel a booking yet.
    with SessionLocal() as db:
        db.add(
            Booking(slot_id=slot_id, status=BookingStatus.CANCELLED.value, **PATIENT)
        )
        db.commit()

    response = client.delete(f"/slots/{slot_id}")

    assert response.status_code == 409


def test_removing_an_unknown_slot_returns_404(client):
    response = client.delete("/slots/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Slot not found"
