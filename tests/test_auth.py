from sqlalchemy import select

from app.auth.models import User
from app.core.database import SessionLocal
from app.core.security import verify_password

ALI = {
    "email": "ali@example.com",
    "password": "correct-password",
    "full_name": "Ali Hassan",
    "phone": "+201000000000",
}


def test_registering_creates_a_patient(client):
    response = client.post("/auth/register", json=ALI)

    assert response.status_code == 201
    # The exact match also proves that no password or hash is sent back.
    assert response.json() == {
        "id": 1,
        "email": "ali@example.com",
        "full_name": "Ali Hassan",
        "phone": "+201000000000",
        "role": "patient",
    }


def test_password_is_saved_as_a_hash(client):
    client.post("/auth/register", json=ALI)

    with SessionLocal() as db:
        user = db.scalars(select(User)).one()
        assert user.password_hash != ALI["password"]
        assert verify_password(ALI["password"], user.password_hash)


def test_registering_the_same_email_twice_returns_409(client):
    client.post("/auth/register", json=ALI)

    # Different capital letters, but still the same email.
    response = client.post("/auth/register", json={**ALI, "email": "ALI@Example.com"})

    assert response.status_code == 409
    assert response.json()["detail"] == "This email is already registered"


def test_registering_as_admin_still_creates_a_patient(client):
    response = client.post("/auth/register", json={**ALI, "role": "admin"})

    assert response.status_code == 201
    assert response.json()["role"] == "patient"


def test_short_password_is_rejected(client):
    response = client.post("/auth/register", json={**ALI, "password": "short"})

    assert response.status_code == 422
