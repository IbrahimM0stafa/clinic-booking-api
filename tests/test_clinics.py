import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.auth.models import Role, User
from app.clinics.models import Clinic
from app.core.database import SessionLocal

ADMIN = {
    "email": "admin@example.com",
    "password": "admin-password",
    "full_name": "Sara Adel",
    "phone": "+201000000000",
}
DOCTOR = {
    "specialty": "Dentist",
    "account": {
        "email": "mona@example.com",
        "password": "doctor-password",
        "full_name": "Dr. Mona",
        "phone": "+201000000000",
    },
}
CLINIC = {"name": "Delta Clinic", "timezone": "Africa/Cairo", "admin": ADMIN}


def test_owner_creates_a_clinic_whose_admin_can_add_doctors(client, owner_headers):
    created = client.post("/clinics", json=CLINIC, headers=owner_headers)
    assert created.status_code == 201
    clinic = created.json()
    assert clinic == {"id": 1, "name": "Delta Clinic", "timezone": "Africa/Cairo"}

    login = client.post(
        "/auth/login",
        data={"username": ADMIN["email"], "password": ADMIN["password"]},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    doctor = client.post("/doctors", json=DOCTOR, headers=headers)

    assert doctor.status_code == 201
    assert doctor.json()["clinic_id"] == clinic["id"]


def test_only_the_platform_owner_can_create_clinics(client, admin_headers):
    response = client.post("/clinics", json=CLINIC, headers=admin_headers)

    assert response.status_code == 403


def test_clinic_is_not_saved_if_the_admin_email_is_taken(client, owner_headers):
    client.post("/auth/register", json=ADMIN)

    response = client.post("/clinics", json=CLINIC, headers=owner_headers)

    assert response.status_code == 409
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Clinic)) == 0


def test_unknown_timezone_is_rejected(client, owner_headers):
    response = client.post(
        "/clinics", json={**CLINIC, "timezone": "Egypt/Giza"}, headers=owner_headers
    )

    assert response.status_code == 422


def test_only_admins_can_add_doctors(client, patient_headers):
    assert client.post("/doctors", json=DOCTOR).status_code == 401
    response = client.post("/doctors", json=DOCTOR, headers=patient_headers)
    assert response.status_code == 403


def test_adding_a_doctor_creates_their_login(client, admin_headers):
    doctor = client.post("/doctors", json=DOCTOR, headers=admin_headers)
    assert doctor.json() == {
        "id": 1,
        "clinic_id": 1,
        "name": "Dr. Mona",
        "specialty": "Dentist",
    }

    login = client.post(
        "/auth/login",
        data={"username": "mona@example.com", "password": "doctor-password"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/auth/me", headers=headers).json()["role"] == "doctor"


def test_doctor_is_not_saved_if_the_email_is_taken(client, admin_headers):
    client.post("/doctors", json=DOCTOR, headers=admin_headers)

    response = client.post("/doctors", json=DOCTOR, headers=admin_headers)

    assert response.status_code == 409
    assert len(client.get("/doctors").json()) == 1


def test_admin_cannot_choose_another_clinic(client, admin_headers):
    response = client.post(
        "/doctors", json={**DOCTOR, "clinic_id": 999}, headers=admin_headers
    )

    assert response.json()["clinic_id"] == 1


def test_anyone_can_browse_clinics_and_their_doctors(
    client, admin_headers, owner_headers
):
    client.post("/doctors", json=DOCTOR, headers=admin_headers)
    client.post("/clinics", json=CLINIC, headers=owner_headers)

    clinics = client.get("/clinics").json()
    assert [clinic["name"] for clinic in clinics] == ["Nile Clinic", "Delta Clinic"]
    assert len(client.get("/clinics/1/doctors").json()) == 1
    assert client.get("/clinics/2/doctors").json() == []
    assert client.get("/clinics/999/doctors").status_code == 404


@pytest.mark.parametrize("role, clinic_id", [(Role.ADMIN, None), (Role.PATIENT, 1)])
def test_database_refuses_a_clinic_that_does_not_fit_the_role(
    client, admin_headers, role, clinic_id
):
    user = User(
        email="wrong@example.com",
        password_hash="not used",
        full_name="Wrong",
        phone="+201000000000",
        role=role.value,
        clinic_id=clinic_id,
    )
    with SessionLocal() as db, pytest.raises(IntegrityError, match="ck_user_clinic"):
        db.add(user)
        db.commit()
