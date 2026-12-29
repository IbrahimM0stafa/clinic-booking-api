from sqlalchemy import select

from app.auth import service
from app.auth.models import User
from app.core.database import SessionLocal
from app.core.security import create_access_token, verify_password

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
        "clinic_id": None,
    }


def test_staff_can_see_which_clinic_they_belong_to(
    client, admin_headers, doctor_headers, other_clinic_admin_headers, owner_headers
):
    def my_clinic(headers):
        return client.get("/auth/me", headers=headers).json()["clinic_id"]

    assert my_clinic(admin_headers) == 1
    assert my_clinic(doctor_headers) == 1
    assert my_clinic(other_clinic_admin_headers) == 2
    assert my_clinic(owner_headers) is None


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


def log_in(client, email=ALI["email"], password=ALI["password"]):
    # Login takes form fields, not JSON. The OAuth2 standard names the first one
    # "username", and we put the email in it.
    return client.post("/auth/login", data={"username": email, "password": password})


def test_login_gives_a_token_that_identifies_the_user(client):
    client.post("/auth/register", json=ALI)

    login = log_in(client)
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"

    token = login.json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == ALI["email"]


def test_login_ignores_capital_letters_in_the_email(client):
    client.post("/auth/register", json=ALI)

    assert log_in(client, email="ALI@Example.com").status_code == 200


def test_wrong_password_and_unknown_email_get_the_same_answer(client):
    client.post("/auth/register", json=ALI)

    wrong_password = log_in(client, password="wrong-password")
    unknown_email = log_in(client, email="nobody@example.com")

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_me_without_a_token_returns_401(client):
    assert client.get("/auth/me").status_code == 401


def test_me_with_an_invalid_token_returns_401(client):
    response = client.get("/auth/me", headers={"Authorization": "Bearer nonsense"})

    assert response.status_code == 401


def test_token_of_a_deleted_user_returns_401(client):
    headers = {"Authorization": f"Bearer {create_access_token(999, token_version=1)}"}

    assert client.get("/auth/me", headers=headers).status_code == 401


def test_changing_the_password(client):
    client.post("/auth/register", json=ALI)
    headers = {"Authorization": f"Bearer {log_in(client).json()['access_token']}"}

    response = client.post(
        "/auth/change-password",
        json={"current_password": ALI["password"], "new_password": "new-password"},
        headers=headers,
    )

    assert response.status_code == 204
    assert log_in(client).status_code == 401
    assert log_in(client, password="new-password").status_code == 200


def test_changing_the_password_needs_the_current_one(client):
    client.post("/auth/register", json=ALI)
    headers = {"Authorization": f"Bearer {log_in(client).json()['access_token']}"}

    response = client.post(
        "/auth/change-password",
        json={"current_password": "wrong-password", "new_password": "new-password"},
        headers=headers,
    )

    assert response.status_code == 403
    assert log_in(client).status_code == 200


def bearer(login) -> dict[str, str]:
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def change_password(client, headers, new_password: str = "new-password"):
    return client.post(
        "/auth/change-password",
        json={"current_password": ALI["password"], "new_password": new_password},
        headers=headers,
    )


def test_changing_the_password_cancels_every_old_login(client):
    client.post("/auth/register", json=ALI)
    laptop = bearer(log_in(client))
    phone = bearer(log_in(client))

    assert change_password(client, laptop).status_code == 204

    assert client.get("/auth/me", headers=laptop).status_code == 401
    assert client.get("/auth/me", headers=phone).status_code == 401
    new_login = bearer(log_in(client, password="new-password"))
    assert client.get("/auth/me", headers=new_login).status_code == 200


def test_failed_password_change_keeps_the_login(client):
    client.post("/auth/register", json=ALI)
    headers = bearer(log_in(client))

    client.post(
        "/auth/change-password",
        json={"current_password": "wrong-password", "new_password": "new-password"},
        headers=headers,
    )

    assert client.get("/auth/me", headers=headers).status_code == 200


def test_changing_the_password_keeps_other_users_logged_in(client):
    client.post("/auth/register", json=ALI)
    client.post("/auth/register", json={**ALI, "email": "sara@example.com"})
    sara = bearer(log_in(client, email="sara@example.com"))

    change_password(client, bearer(log_in(client)))

    assert client.get("/auth/me", headers=sara).status_code == 200


def test_login_during_a_password_change_does_not_survive_it(client, monkeypatch):
    client.post("/auth/register", json=ALI)
    owner = bearer(log_in(client))
    check_password = service.verify_password

    def check_then_change(password: str, password_hash: str) -> bool:
        is_correct = check_password(password, password_hash)
        # The old password was just accepted. Now the real owner changes it.
        monkeypatch.setattr(service, "verify_password", check_password)
        assert change_password(client, owner).status_code == 204
        return is_correct

    monkeypatch.setattr(service, "verify_password", check_then_change)
    intruder = bearer(log_in(client))

    assert client.get("/auth/me", headers=intruder).status_code == 401
