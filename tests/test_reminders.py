import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

import pytest
from sqlalchemy import select, update

from app.core.database import SessionLocal
from app.reminders import service, worker
from app.reminders.models import Notification
from app.slots.models import Slot

ALI = "patient@fixture.example.com"


@pytest.fixture
def sent(monkeypatch) -> list[tuple[str, str]]:
    """Collects emails instead of sending them, as (address, text)."""
    emails: list[tuple[str, str]] = []
    monkeypatch.setattr(
        service, "send_email", lambda to, subject, text: emails.append((to, text))
    )
    return emails


def reminder_times() -> list[datetime]:
    with SessionLocal() as db:
        return list(db.scalars(select(Notification.send_at)))


def make_reminders_due() -> None:
    with SessionLocal() as db:
        db.execute(update(Notification).values(send_at=datetime.now(UTC)))
        db.commit()


def test_booking_plans_a_reminder_24_hours_before(booking_id):
    # The appointment is on 6 January at 10:00 in Cairo, which is 08:00 in UTC.
    assert reminder_times() == [datetime(2030, 1, 5, 8, 0, tzinfo=UTC)]


def test_no_reminder_when_booking_less_than_24_hours_ahead(
    client, doctor_headers, patient_headers
):
    starts_at = datetime.now(UTC) + timedelta(hours=23)
    slot = client.post(
        "/slots",
        json={
            "starts_at": starts_at.isoformat(),
            "ends_at": (starts_at + timedelta(minutes=30)).isoformat(),
        },
        headers=doctor_headers,
    )

    booking = client.post(
        "/bookings", json={"slot_id": slot.json()["id"]}, headers=patient_headers
    )

    assert booking.status_code == 201
    assert reminder_times() == []


def test_moving_a_booking_moves_its_reminder(
    client, booking_id, later_slot_id, patient_headers
):
    client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": later_slot_id},
        headers=patient_headers,
    )

    assert reminder_times() == [datetime(2030, 1, 5, 9, 0, tzinfo=UTC)]


def test_refused_move_keeps_the_reminder(
    client, booking_id, later_slot_id, patient_headers, other_patient_headers
):
    client.post(
        "/bookings", json={"slot_id": later_slot_id}, headers=other_patient_headers
    )
    before = reminder_times()

    client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": later_slot_id},
        headers=patient_headers,
    )

    assert len(before) == 2
    assert reminder_times() == before


def test_cancelling_a_booking_removes_its_reminder(client, booking_id, patient_headers):
    client.post(f"/bookings/{booking_id}/cancel", headers=patient_headers)

    assert reminder_times() == []


def test_due_reminder_is_sent_once(booking_id, sent):
    make_reminders_due()

    service.send_due_reminders()
    service.send_due_reminders()

    assert len(sent) == 1
    address, text = sent[0]
    assert address == ALI
    # The time is the clinic's, not UTC.
    assert "Sunday 6 January 2030 at 10:00" in text
    assert "mona" in text and "Nile Clinic" in text


def test_reminder_is_not_sent_early(booking_id, sent):
    service.send_due_reminders()

    assert sent == []


def test_reminder_is_sent_again_after_moving(
    client, booking_id, later_slot_id, patient_headers, sent
):
    make_reminders_due()
    service.send_due_reminders()
    client.post(
        f"/bookings/{booking_id}/reschedule",
        json={"slot_id": later_slot_id},
        headers=patient_headers,
    )
    make_reminders_due()
    service.send_due_reminders()

    assert len(sent) == 2
    assert "at 11:00" in sent[1][1]


def test_failed_email_is_tried_again_and_does_not_block_others(
    client, booking_id, later_slot_id, other_patient_headers, sent, monkeypatch
):
    client.post(
        "/bookings", json={"slot_id": later_slot_id}, headers=other_patient_headers
    )
    make_reminders_due()
    working = service.send_email

    def fail_for_ali(to: str, subject: str, text: str) -> None:
        if to == ALI:
            raise OSError("the email server is down")
        working(to, subject, text)

    monkeypatch.setattr(service, "send_email", fail_for_ali)
    service.send_due_reminders()
    assert [address for address, _ in sent] == ["other-patient@fixture.example.com"]

    monkeypatch.setattr(service, "send_email", working)
    service.send_due_reminders()
    assert [address for address, _ in sent] == [
        "other-patient@fixture.example.com",
        ALI,
    ]


def test_no_reminder_after_the_appointment_has_started(booking_id, sent):
    make_reminders_due()
    started = datetime.now(UTC) - timedelta(minutes=5)
    with SessionLocal() as db:
        db.execute(
            update(Slot).values(
                starts_at=started, ends_at=started + timedelta(minutes=30)
            )
        )
        db.commit()

    service.send_due_reminders()

    assert sent == []


def test_two_workers_at_once_send_one_email(booking_id, sent, monkeypatch):
    make_reminders_due()
    working = service.send_email

    def send_slowly(to: str, subject: str, text: str) -> None:
        time.sleep(0.3)  # long enough for the other worker to reach the same reminder
        working(to, subject, text)

    monkeypatch.setattr(service, "send_email", send_slowly)
    barrier = Barrier(2)

    def run_worker(_: int) -> None:
        barrier.wait()
        service.send_due_reminders()

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run_worker, range(2)))

    assert len(sent) == 1


def test_run_once_sends_and_stops(booking_id, sent):
    make_reminders_due()

    worker.main(["--once"])

    assert len(sent) == 1


def test_run_once_reports_a_failed_email(booking_id, monkeypatch, caplog):
    def fail(to: str, subject: str, text: str) -> None:
        raise OSError(f"{to} was refused")

    monkeypatch.setattr(service, "send_email", fail)
    make_reminders_due()

    # Exits with an error, so GitHub Actions marks the run as failed.
    with pytest.raises(SystemExit, match="1 reminder"):
        worker.main(["--once"])

    # Logs may be readable by others, so they never contain a patient's email.
    assert "OSError" in caplog.text
    assert ALI not in caplog.text
