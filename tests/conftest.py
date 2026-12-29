"""Shared test setup. Tests use a separate database, so your real data is safe."""

import os
from datetime import UTC, datetime, timedelta

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql+psycopg://clinic:clinic@localhost:5433/clinic_test"
)
# Must be set before the app is imported, because app.core.config reads it on import.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["JWT_SECRET"] = "for-tests-only-not-a-real-secret-value"
os.environ["CORS_ORIGINS"] = '["https://web.example.com"]'

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.auth.models import Role, User  # noqa: E402
from app.clinics.models import Clinic  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.doctors.models import Doctor  # noqa: E402
from app.main import app  # noqa: E402
from app.slots.models import Slot  # noqa: E402


@pytest.fixture(scope="session")
def migrated_database():
    """Once per test run: rebuild the test database using the real migrations."""
    # This deletes everything, so refuse to run on any other database.
    assert engine.url.database.endswith("_test")
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
def client(migrated_database):
    # Every test starts with empty tables, and ids start again from 1.
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    with TestClient(app) as test_client:
        yield test_client


def save_user(role: Role, clinic_id: int | None = None, name: str = "user") -> int:
    """Saves a user directly, without hashing a password, which is slow on purpose."""
    with SessionLocal() as db:
        user = User(
            email=f"{name}@fixture.example.com",
            password_hash="not used",
            full_name=name,
            phone="+201000000000",
            role=role.value,
            clinic_id=clinic_id,
        )
        db.add(user)
        db.commit()
        return user.id


def save_doctor(name: str, clinic_id: int = 1) -> int:
    user_id = save_user(Role.DOCTOR, clinic_id, name)
    with SessionLocal() as db:
        doctor = Doctor(
            clinic_id=clinic_id, user_id=user_id, name=name, specialty="Dentist"
        )
        db.add(doctor)
        db.commit()
        return doctor.id


def headers_for(user_id: int) -> dict[str, str]:
    """The header that proves who the user is."""
    return {"Authorization": f"Bearer {create_access_token(user_id, token_version=1)}"}


def doctor_headers_for(doctor_id: int) -> dict[str, str]:
    with SessionLocal() as db:
        return headers_for(db.get_one(Doctor, doctor_id).user_id)


@pytest.fixture
def owner_headers(client) -> dict[str, str]:
    return headers_for(save_user(Role.PLATFORM_OWNER, name="owner"))


@pytest.fixture
def admin_headers(client) -> dict[str, str]:
    """The admin of clinic 1."""
    with SessionLocal() as db:
        db.add(Clinic(name="Nile Clinic", timezone="Africa/Cairo"))
        db.commit()
    return headers_for(save_user(Role.ADMIN, clinic_id=1, name="admin"))


@pytest.fixture
def patient_id(client) -> int:
    return save_user(Role.PATIENT, name="patient")


@pytest.fixture
def patient_headers(patient_id) -> dict[str, str]:
    return headers_for(patient_id)


@pytest.fixture
def other_patient_headers(client) -> dict[str, str]:
    return headers_for(save_user(Role.PATIENT, name="other-patient"))


@pytest.fixture
def ten_patient_ids(client) -> list[int]:
    return [save_user(Role.PATIENT, name=f"patient{n}") for n in range(10)]


@pytest.fixture
def doctor_id(admin_headers) -> int:
    """Doctor 1, who works in clinic 1."""
    return save_doctor("mona")


@pytest.fixture
def doctor_headers(doctor_id) -> dict[str, str]:
    return doctor_headers_for(doctor_id)


@pytest.fixture
def second_doctor_headers(doctor_id) -> dict[str, str]:
    """Doctor 2, who works in the same clinic as doctor 1."""
    return doctor_headers_for(save_doctor("omar"))


@pytest.fixture
def other_clinic_id(admin_headers) -> int:
    """Clinic 2."""
    with SessionLocal() as db:
        clinic = Clinic(name="Delta Clinic", timezone="Africa/Cairo")
        db.add(clinic)
        db.commit()
        return clinic.id


@pytest.fixture
def other_clinic_doctor_headers(doctor_id, other_clinic_id) -> dict[str, str]:
    return doctor_headers_for(save_doctor("laila", other_clinic_id))


@pytest.fixture
def other_clinic_admin_headers(other_clinic_id) -> dict[str, str]:
    return headers_for(save_user(Role.ADMIN, other_clinic_id, "other-admin"))


@pytest.fixture
def slot_id(client, doctor_headers) -> int:
    """Doctor 1's slot, from 10:00 to 10:30."""
    slot = client.post(
        "/slots",
        json={
            "starts_at": "2030-01-06T10:00:00+02:00",
            "ends_at": "2030-01-06T10:30:00+02:00",
        },
        headers=doctor_headers,
    )
    return slot.json()["id"]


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


@pytest.fixture
def booking_id(client, slot_id, patient_headers) -> int:
    """The patient's booking for doctor 1's slot."""
    booking = client.post(
        "/bookings", json={"slot_id": slot_id}, headers=patient_headers
    )
    return booking.json()["id"]


@pytest.fixture
def past_slot_id(doctor_id) -> int:
    """A slot that started an hour ago. Saved directly, because the API refuses it."""
    starts_at = datetime.now(UTC) - timedelta(hours=1)
    with SessionLocal() as db:
        slot = Slot(
            doctor_id=doctor_id,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(minutes=30),
        )
        db.add(slot)
        db.commit()
        return slot.id
