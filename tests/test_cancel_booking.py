from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.auth.models import User
from app.bookings.models import Booking, BookingStatus
from app.bookings.service import cancel_booking
from app.core.database import SessionLocal
from app.core.errors import ConflictError


def test_cancelling_a_booking(client, booking_id, patient_headers):
    response = client.post(f"/bookings/{booking_id}/cancel", headers=patient_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


def test_cancelled_slot_can_be_booked_by_someone_else(
    client, slot_id, booking_id, patient_headers, other_patient_headers
):
    client.post(f"/bookings/{booking_id}/cancel", headers=patient_headers)

    assert len(client.get("/doctors/1/slots").json()) == 1
    response = client.post(
        "/bookings", json={"slot_id": slot_id}, headers=other_patient_headers
    )
    assert response.status_code == 201


def test_patient_cannot_cancel_someone_elses_booking(
    client, booking_id, other_patient_headers
):
    response = client.post(
        f"/bookings/{booking_id}/cancel", headers=other_patient_headers
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Booking not found"
    assert client.get("/doctors/1/slots").json() == []  # still booked


def test_cancelling_twice_returns_409(client, booking_id, patient_headers):
    client.post(f"/bookings/{booking_id}/cancel", headers=patient_headers)

    response = client.post(f"/bookings/{booking_id}/cancel", headers=patient_headers)

    assert response.status_code == 409
    assert response.json()["detail"] == "This booking is already cancelled"


def test_cancelling_after_the_appointment_started_returns_409(
    client, past_slot_id, patient_id, patient_headers
):
    # Saved directly, because the API refuses to book a past slot.
    with SessionLocal() as db:
        booking = Booking(
            slot_id=past_slot_id,
            patient_id=patient_id,
            status=BookingStatus.BOOKED.value,
        )
        db.add(booking)
        db.commit()
        booking_id = booking.id

    response = client.post(f"/bookings/{booking_id}/cancel", headers=patient_headers)

    assert response.status_code == 409
    assert response.json()["detail"] == "This appointment has already started"


def test_only_patients_can_cancel(client, booking_id, admin_headers):
    path = f"/bookings/{booking_id}/cancel"

    assert client.post(path).status_code == 401
    assert client.post(path, headers=admin_headers).status_code == 403


def test_ten_cancel_requests_at_once_cancel_only_once(booking_id, patient_id):
    attempts = 10
    barrier = Barrier(attempts)  # holds every thread until all ten are ready

    def try_to_cancel(_: int) -> str:
        with SessionLocal() as db:
            patient = db.get_one(User, patient_id)
            barrier.wait()
            try:
                cancel_booking(db, patient, booking_id)
                return "cancelled"
            except ConflictError:
                return "refused"

    with ThreadPoolExecutor(max_workers=attempts) as pool:
        results = list(pool.map(try_to_cancel, range(attempts)))

    assert results.count("cancelled") == 1
    assert results.count("refused") == attempts - 1
