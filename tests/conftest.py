"""Shared test setup. Tests use a separate database, so your real data is safe."""

import os
from datetime import UTC, datetime, timedelta

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql+psycopg://clinic:clinic@localhost:5433/clinic_test"
)
# Must be set before the app is imported, because app.core.config reads it on import.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["JWT_SECRET"] = "for-tests-only-not-a-real-secret-value"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.auth.models import Role, User  # noqa: E402
from app.clinics.models import Clinic  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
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


def log_in_as(role: Role, clinic_id: int | None = None) -> dict[str, str]:
    """Saves a user directly and returns the header that proves who they are.
    This skips the password, because hashing one is slow on purpose."""
    with SessionLocal() as db:
        user = User(
            email=f"{role.value}-{clinic_id}@example.com",
            password_hash="not used",
            full_name="Test User",
            phone="+201000000000",
            role=role.value,
            clinic_id=clinic_id,
        )
        db.add(user)
        db.commit()
        return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.fixture
def owner_headers(client) -> dict[str, str]:
    return log_in_as(Role.PLATFORM_OWNER)


@pytest.fixture
def admin_headers(client) -> dict[str, str]:
    """The admin of clinic 1."""
    with SessionLocal() as db:
        clinic = Clinic(name="Nile Clinic", timezone="Africa/Cairo")
        db.add(clinic)
        db.commit()
        clinic_id = clinic.id
    return log_in_as(Role.ADMIN, clinic_id)


@pytest.fixture
def slot_id(client, admin_headers) -> int:
    doctor = client.post(
        "/doctors",
        json={"name": "Dr. Mona", "specialty": "Dentist"},
        headers=admin_headers,
    )
    slot = client.post(
        f"/doctors/{doctor.json()['id']}/slots",
        json={
            "starts_at": "2030-01-06T10:00:00+02:00",
            "ends_at": "2030-01-06T10:30:00+02:00",
        },
    )
    return slot.json()["id"]


@pytest.fixture
def past_slot_id(client, admin_headers) -> int:
    """A slot that started an hour ago. Saved directly, because the API refuses it."""
    doctor = client.post(
        "/doctors",
        json={"name": "Dr. Mona", "specialty": "Dentist"},
        headers=admin_headers,
    )
    starts_at = datetime.now(UTC) - timedelta(hours=1)
    with SessionLocal() as db:
        slot = Slot(
            doctor_id=doctor.json()["id"],
            starts_at=starts_at,
            ends_at=starts_at + timedelta(minutes=30),
        )
        db.add(slot)
        db.commit()
        return slot.id


@pytest.fixture
def patient_headers(client) -> dict[str, str]:
    return log_in_as(Role.PATIENT)
