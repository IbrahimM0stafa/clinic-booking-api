from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import func, select

from app.auth.models import User
from app.bookings.models import BookingEvent
from app.bookings.service import cancel_booking
from app.core.database import SessionLocal
from app.core.errors import ConflictError
from app.doctors.models import Doctor
from app.slots.service import delete_slot

TEN = "2030-01-06T08:00:00Z"  # 10:00 in Cairo
ELEVEN = "2030-01-06T09:00:00Z"


def test_history_shows_every_change_in_order(
    client, booking_id, later_slot_id, patient_headers, admin_headers
):
    client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": later_slot_id},
        headers=patient_headers,
    )
    client.post(f"/bookings/{booking_id}/cancel", headers=patient_headers)

    response = client.get(f"/bookings/{booking_id}/history", headers=admin_headers)

    assert response.status_code == 200
    events = response.json()
    assert all(event.pop("created_at") for event in events)
    assert events == [
        {"type": "booked", "by": "patient", "starts_at": TEN, "old_starts_at": None},
        {"type": "moved", "by": "patient", "starts_at": ELEVEN, "old_starts_at": TEN},
        {
            "type": "cancelled",
            "by": "patient",
            "starts_at": ELEVEN,
            "old_starts_at": None,
        },
    ]


def test_refused_changes_are_not_recorded(
    client, slot_id, booking_id, later_slot_id, patient_headers, other_patient_headers
):
    client.post(
        "/bookings", json={"slot_id": later_slot_id}, headers=other_patient_headers
    )

    # Both are refused: the first slot is taken, and so is the later one.
    client.post("/bookings", json={"slot_id": slot_id}, headers=other_patient_headers)
    client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": later_slot_id},
        headers=patient_headers,
    )

    with SessionLocal() as db:
        # Only the two successful bookings.
        assert db.scalar(select(func.count()).select_from(BookingEvent)) == 2


def test_slot_that_a_booking_moved_away_from_cannot_be_removed(
    client, slot_id, booking_id, later_slot_id, patient_headers, doctor_headers
):
    client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": later_slot_id},
        headers=patient_headers,
    )

    response = client.delete(f"/slots/{slot_id}", headers=doctor_headers)

    assert response.status_code == 409
    assert response.json()["detail"] == "This slot has bookings"


def test_admin_cannot_read_another_clinics_history(
    client, booking_id, other_clinic_admin_headers
):
    response = client.get(
        f"/bookings/{booking_id}/history", headers=other_clinic_admin_headers
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Booking not found"


def test_only_admins_can_read_the_history(client, booking_id, patient_headers):
    path = f"/bookings/{booking_id}/history"

    assert client.get(path).status_code == 401
    assert client.get(path, headers=patient_headers).status_code == 403


def test_cancelling_while_the_doctor_removes_the_slot(
    booking_id, slot_id, patient_id, doctor_id
):
    """Both touch the booking and the slot, so the wrong kind of lock on the booking
    makes them wait for each other, and PostgreSQL stops one with a deadlock error."""
    barrier = Barrier(2)

    def cancel() -> str:
        with SessionLocal() as db:
            patient = db.get_one(User, patient_id)
            barrier.wait()
            cancel_booking(db, patient, booking_id)
            return "cancelled"

    def remove_slot() -> str:
        with SessionLocal() as db:
            doctor = db.get_one(User, db.get_one(Doctor, doctor_id).user_id)
            barrier.wait()
            try:
                delete_slot(db, doctor, slot_id)
                return "removed"
            except ConflictError:
                return "refused"

    with ThreadPoolExecutor(max_workers=2) as pool:
        cancelling, removing = pool.submit(cancel), pool.submit(remove_slot)

        assert cancelling.result() == "cancelled"
        assert removing.result() == "refused"
