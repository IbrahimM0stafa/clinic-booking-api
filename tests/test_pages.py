from datetime import UTC, datetime, timedelta

import pytest

from app.bookings.models import Booking, BookingStatus
from app.core.database import SessionLocal
from app.slots.models import Slot


@pytest.fixture
def twenty_five_bookings(doctor_id, patient_id) -> None:
    """Bookings 1 to 25, one per day. The first five are cancelled."""
    first_day = datetime(2030, 1, 1, 10, 0, tzinfo=UTC)
    with SessionLocal() as db:
        for number in range(25):
            starts_at = first_day + timedelta(days=number)
            slot = Slot(
                doctor_id=doctor_id,
                starts_at=starts_at,
                ends_at=starts_at + timedelta(minutes=30),
            )
            db.add(slot)
            db.flush()
            status = BookingStatus.CANCELLED if number < 5 else BookingStatus.BOOKED
            db.add(Booking(slot_id=slot.id, patient_id=patient_id, status=status.value))
            db.flush()
        db.commit()


@pytest.fixture(params=["/bookings/mine", "/bookings"])
def read_page(request, client, patient_headers, admin_headers):
    """Runs each test twice: for the patient's list and for the admin's."""
    path = request.param
    headers = patient_headers if path == "/bookings/mine" else admin_headers

    def read(params: str = "") -> tuple[list[int], int]:
        response = client.get(f"{path}?{params}", headers=headers)
        assert response.status_code == 200, response.text
        page = response.json()
        return [booking["id"] for booking in page["items"]], page["total"]

    return read


def test_first_page_has_twenty_bookings(twenty_five_bookings, read_page):
    assert read_page() == (list(range(1, 21)), 25)


def test_pages_cover_every_booking_once(twenty_five_bookings, read_page):
    pages = [read_page(f"limit=10&offset={offset}")[0] for offset in (0, 10, 20)]

    assert [len(page) for page in pages] == [10, 10, 5]
    assert sum(pages, []) == list(range(1, 26))


def test_page_after_the_end_is_empty(twenty_five_bookings, read_page):
    assert read_page("offset=100") == ([], 25)


def test_total_respects_the_filters(twenty_five_bookings, read_page):
    assert read_page("status=cancelled&limit=2") == ([1, 2], 5)


@pytest.mark.parametrize("params", ["limit=0", "limit=101", "offset=-1"])
def test_invalid_page_is_rejected(client, patient_headers, params):
    response = client.get(f"/bookings/mine?{params}", headers=patient_headers)

    assert response.status_code == 422
