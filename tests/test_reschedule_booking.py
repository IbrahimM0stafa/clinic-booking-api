from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from app.auth.models import User
from app.bookings.models import Booking
from app.bookings.schemas import RescheduleRequest
from app.bookings.service import reschedule_booking
from app.core.database import SessionLocal
from app.core.errors import ConflictError


@pytest.fixture
def later_slot_id(client, doctor_headers) -> int:
    """Doctor 1's slot from 11:00 to 11:30, an hour after the booked one."""
    slot = client.post(
        "/slots",
        json={
            "starts_at": "2030-01-06T11:00:00+02:00",
            "ends_at": "2030-01-06T11:30:00+02:00",
        },
        headers=doctor_headers,
    )
    return slot.json()["id"]


def booked_slot(booking_id: int) -> int:
    with SessionLocal() as db:
        return db.get_one(Booking, booking_id).slot_id


def test_rescheduling_moves_the_booking_and_frees_the_old_slot(
    client, slot_id, booking_id, later_slot_id, patient_headers
):
    response = client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": later_slot_id},
        headers=patient_headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == booking_id
    assert response.json()["slot_id"] == later_slot_id
    free_slots = client.get("/doctors/1/slots").json()
    assert [slot["id"] for slot in free_slots] == [slot_id]


def test_failed_reschedule_keeps_the_original_booking(
    client, slot_id, booking_id, later_slot_id, patient_headers, other_patient_headers
):
    client.post(
        "/bookings", json={"slot_id": later_slot_id}, headers=other_patient_headers
    )

    response = client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": later_slot_id},
        headers=patient_headers,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "This slot is already booked"
    assert booked_slot(booking_id) == slot_id
    assert client.get("/doctors/1/slots").json() == []  # both are still taken


def test_patient_cannot_move_someone_elses_booking(
    client, slot_id, booking_id, later_slot_id, other_patient_headers
):
    response = client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": later_slot_id},
        headers=other_patient_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Booking not found"
    assert booked_slot(booking_id) == slot_id


def test_cancelled_booking_cannot_be_moved(
    client, booking_id, later_slot_id, patient_headers
):
    client.post(f"/bookings/{booking_id}/cancel", headers=patient_headers)

    response = client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": later_slot_id},
        headers=patient_headers,
    )

    assert response.status_code == 409


def test_moving_to_an_unknown_slot_returns_404(client, booking_id, patient_headers):
    response = client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": 999},
        headers=patient_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Slot not found"


def test_moving_to_a_past_slot_returns_409(
    client, booking_id, past_slot_id, patient_headers
):
    response = client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": past_slot_id},
        headers=patient_headers,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "This slot is in the past"


def test_moving_to_the_same_slot_returns_409(
    client, slot_id, booking_id, patient_headers
):
    response = client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": slot_id},
        headers=patient_headers,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Your booking is already in this slot"


def test_moving_to_another_doctor_returns_409(
    client, booking_id, second_doctor_headers, patient_headers
):
    other_slot = client.post(
        "/slots",
        json={
            "starts_at": "2030-01-06T11:00:00+02:00",
            "ends_at": "2030-01-06T11:30:00+02:00",
        },
        headers=second_doctor_headers,
    )

    response = client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": other_slot.json()["id"]},
        headers=patient_headers,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Choose a slot with the same doctor"


def test_only_patients_can_reschedule(client, booking_id, later_slot_id, admin_headers):
    path = f"/bookings/{booking_id}/reschedule"
    body = {"slot_id": later_slot_id}

    assert client.post(path, json=body).status_code == 401
    assert client.post(path, json=body, headers=admin_headers).status_code == 403


def test_two_patients_swapping_slots_at_once_are_both_refused(
    client, slot_id, booking_id, later_slot_id, patient_id, other_patient_headers
):
    """Each wants the slot the other one has. Without a lock, they would wait for
    each other forever, and PostgreSQL would stop one with a deadlock error."""
    other_booking = client.post(
        "/bookings", json={"slot_id": later_slot_id}, headers=other_patient_headers
    ).json()
    barrier = Barrier(2)

    def try_to_move(patient_id: int, booking_id: int, new_slot_id: int) -> str:
        with SessionLocal() as db:
            patient = db.get_one(User, patient_id)
            barrier.wait()
            try:
                data = RescheduleRequest(slot_id=new_slot_id)
                reschedule_booking(db, patient, booking_id, data)
                return "moved"
            except ConflictError:
                return "refused"

    with ThreadPoolExecutor(max_workers=2) as pool:
        for _ in range(20):  # a deadlock needs unlucky timing, so try many times
            first = pool.submit(try_to_move, patient_id, booking_id, later_slot_id)
            second = pool.submit(
                try_to_move, other_booking["patient_id"], other_booking["id"], slot_id
            )
            assert [first.result(), second.result()] == ["refused", "refused"]

    assert booked_slot(booking_id) == slot_id
    assert booked_slot(other_booking["id"]) == later_slot_id
