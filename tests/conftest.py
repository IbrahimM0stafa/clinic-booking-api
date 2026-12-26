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

from app.core.database import Base, SessionLocal, engine  # noqa: E402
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


@pytest.fixture
def slot_id(client) -> int:
    doctor = client.post("/doctors", json={"name": "Dr. Mona", "specialty": "Dentist"})
    slot = client.post(
        f"/doctors/{doctor.json()['id']}/slots",
        json={
            "starts_at": "2030-01-06T10:00:00+02:00",
            "ends_at": "2030-01-06T10:30:00+02:00",
        },
    )
    return slot.json()["id"]


@pytest.fixture
def past_slot_id(client) -> int:
    """A slot that started an hour ago. Saved directly, because the API refuses it."""
    doctor = client.post("/doctors", json={"name": "Dr. Mona", "specialty": "Dentist"})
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
    """Registers a patient, logs in, and returns the header that proves it."""
    account = {
        "email": "patient@example.com",
        "password": "patient-password",
        "full_name": "Ali Hassan",
        "phone": "+201000000000",
    }
    client.post("/auth/register", json=account)
    login = client.post(
        "/auth/login",
        data={"username": account["email"], "password": account["password"]},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}
