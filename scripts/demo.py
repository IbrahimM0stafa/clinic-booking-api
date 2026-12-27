"""Plays the full story against a running API, the way real users would.

    python scripts/demo.py                          # the API on this computer
    python scripts/demo.py https://example.com      # a deployed API

It asks for the platform owner's login. The other accounts are new each time and get
random passwords that nobody sees.
"""

import secrets
import sys
from datetime import UTC, datetime, timedelta
from getpass import getpass
from typing import Any

import httpx

REMINDER_IN = timedelta(minutes=2)


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
    print(f"Using {url}")
    owner_email = input("Owner email: ").strip()
    owner_password = getpass("Owner password (hidden while you type): ")

    # Makes the emails different on every run.
    run = datetime.now(UTC).strftime("%m%d%H%M%S")
    admin = new_account(f"admin-{run}@example.com", "Demo Admin")
    doctor = new_account(f"doctor-{run}@example.com", "Dr. Mona Demo")
    # name+anything@gmail.com arrives in the inbox of name@gmail.com.
    name, domain = owner_email.split("@")
    patient = new_account(f"{name}+patient{run}@{domain}", "Ali Demo")
    other = new_account(f"other-{run}@example.com", "Sara Demo")

    # A sleeping free server can take about a minute to answer the first request.
    with httpx.Client(base_url=url, timeout=90) as api:
        owner_login = log_in(api, owner_email, owner_password)
        clinic = {"name": "Demo Clinic", "timezone": "Africa/Cairo", "admin": admin}
        send(api, "/clinics", clinic, owner_login)
        print("1. The owner created a clinic and its admin")

        body = {"specialty": "Dentist", "account": doctor}
        send(api, "/doctors", body, log_in_as(api, admin))
        print("2. The admin added a doctor")

        # A reminder is due 24 hours before the appointment.
        starts_at = datetime.now(UTC) + timedelta(hours=24) + REMINDER_IN
        times = {
            "starts_at": starts_at.isoformat(),
            "ends_at": (starts_at + timedelta(minutes=30)).isoformat(),
        }
        slot = send(api, "/slots", times, log_in_as(api, doctor))
        print("3. The doctor added a slot")

        send(api, "/auth/register", patient)
        send(api, "/auth/register", other)
        booking = {"slot_id": slot["id"]}
        send(api, "/bookings", booking, log_in_as(api, patient))
        print("4. The patient booked it")

        refused = send(api, "/bookings", booking, log_in_as(api, other), expected=409)
        print(f"5. A second patient was refused: {refused['detail']}")

    due = (starts_at - timedelta(hours=24)).astimezone()  # in this computer's timezone
    print(f"\nReminder to {patient['email']} is due at {due:%H:%M:%S}")


def new_account(email: str, full_name: str) -> dict[str, str]:
    return {
        "email": email,
        "full_name": full_name,
        "phone": "01000000000",
        "password": secrets.token_urlsafe(24),
    }


def log_in_as(api: httpx.Client, account: dict[str, str]) -> dict[str, str]:
    return log_in(api, account["email"], account["password"])


def log_in(api: httpx.Client, email: str, password: str) -> dict[str, str]:
    form = {"username": email, "password": password}
    response = api.post("/auth/login", data=form)
    if response.status_code != 200:
        raise SystemExit(f"Login failed for {email}: {response.status_code}")
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def send(
    api: httpx.Client,
    path: str,
    body: dict[str, Any],
    headers: dict[str, str] | None = None,
    expected: int = 201,
) -> dict[str, Any]:
    response = api.post(path, json=body, headers=headers)
    if response.status_code != expected:
        # Not response.text: an error can repeat the password that was sent.
        raise SystemExit(f"{path} returned {response.status_code}, not {expected}")
    result: dict[str, Any] = response.json()
    return result


if __name__ == "__main__":
    main()
