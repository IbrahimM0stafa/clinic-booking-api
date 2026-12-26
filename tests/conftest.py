"""Shared test setup. Tests use a separate database, so your real data is safe."""

import os

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql+psycopg://clinic:clinic@localhost:5433/clinic_test"
)
# Must be set before the app is imported, because app.core.config reads it on import.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)  # every test starts with empty tables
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
