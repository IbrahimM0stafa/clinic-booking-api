import pytest


@pytest.fixture
def add_slot(client):
    """Returns a function that adds a 30-minute slot starting on the hour, in Cairo."""

    def add(day: str, hour: str, headers: dict[str, str]) -> int:
        slot = client.post(
            "/slots",
            json={
                "starts_at": f"{day}T{hour}:00:00+02:00",
                "ends_at": f"{day}T{hour}:30:00+02:00",
            },
            headers=headers,
        )
        return slot.json()["id"]

    return add


def ids(response, key: str = "id") -> list[int]:
    assert response.status_code == 200, response.text
    body = response.json()
    items = body["items"] if isinstance(body, dict) else body
    return [item[key] for item in items]


def test_filter_doctors_by_specialty(client, doctor_id):
    assert ids(client.get("/doctors")) == [doctor_id]
    assert ids(client.get("/doctors?specialty=dENTIST")) == [doctor_id]
    assert ids(client.get("/doctors?specialty=surgeon")) == []


def test_filter_free_slots_by_date(client, add_slot, doctor_headers):
    first = add_slot("2030-01-06", "10", doctor_headers)
    second = add_slot("2030-01-07", "10", doctor_headers)
    third = add_slot("2030-01-08", "10", doctor_headers)
    path = "/doctors/1/slots"

    assert ids(client.get(path)) == [first, second, third]
    assert ids(client.get(f"{path}?from_date=2030-01-07")) == [second, third]
    assert ids(client.get(f"{path}?to_date=2030-01-07")) == [first, second]
    one_day = f"{path}?from_date=2030-01-07&to_date=2030-01-07"
    assert ids(client.get(one_day)) == [second]


def test_dates_use_the_clinics_timezone(client, add_slot, doctor_headers):
    # 01:00 on 7 January in Cairo is still 6 January in UTC.
    slot_id = add_slot("2030-01-07", "01", doctor_headers)
    path = "/doctors/1/slots"

    assert ids(client.get(f"{path}?from_date=2030-01-07")) == [slot_id]
    assert ids(client.get(f"{path}?to_date=2030-01-06")) == []


def test_filter_the_schedule_by_date(client, add_slot, doctor_headers):
    add_slot("2030-01-06", "10", doctor_headers)
    second = add_slot("2030-01-07", "10", doctor_headers)

    response = client.get("/schedule?from_date=2030-01-07", headers=doctor_headers)

    assert ids(response, "slot_id") == [second]


def test_patient_filters_bookings_by_status(client, slot_id, patient_headers):
    def book() -> int:
        body = {"slot_id": slot_id}
        return client.post("/bookings", json=body, headers=patient_headers).json()["id"]

    cancelled = book()
    client.post(f"/bookings/{cancelled}/cancel", headers=patient_headers)
    active = book()

    def mine(status: str) -> list[int]:
        path = f"/bookings/mine?status={status}"
        return ids(client.get(path, headers=patient_headers))

    assert mine("cancelled") == [cancelled]
    assert mine("booked") == [active]


def test_patient_filters_bookings_by_date(
    client, add_slot, doctor_headers, patient_headers, other_patient_headers
):
    def book(day: str, hour: str, headers: dict[str, str]) -> int:
        body = {"slot_id": add_slot(day, hour, doctor_headers)}
        return client.post("/bookings", json=body, headers=headers).json()["id"]

    first = book("2030-01-06", "10", patient_headers)
    # 01:00 on 7 January in Cairo is still 6 January in UTC.
    second = book("2030-01-07", "01", patient_headers)
    book("2030-01-07", "10", other_patient_headers)  # must never appear

    def mine(filters: str) -> list[int]:
        path = f"/bookings/mine?{filters}"
        return ids(client.get(path, headers=patient_headers))

    assert mine("") == [first, second]
    assert mine("from_date=2030-01-07") == [second]
    assert mine("to_date=2030-01-06") == [first]
    assert mine("from_date=2030-01-07&status=cancelled") == []


def test_admin_filters_bookings_by_doctor_date_and_status(
    client,
    add_slot,
    doctor_headers,
    second_doctor_headers,
    patient_headers,
    admin_headers,
):
    bookings = []
    for day, headers in [
        ("2030-01-06", doctor_headers),
        ("2030-01-07", doctor_headers),
        ("2030-01-07", second_doctor_headers),
    ]:
        body = {"slot_id": add_slot(day, "10", headers)}
        booking = client.post("/bookings", json=body, headers=patient_headers)
        bookings.append(booking.json()["id"])
    first, second, third = bookings
    client.post(f"/bookings/{first}/cancel", headers=patient_headers)

    def found(filters: str) -> list[int]:
        return ids(client.get(f"/bookings?{filters}", headers=admin_headers))

    assert found("") == [first, second, third]
    assert found("doctor_id=1") == [first, second]
    assert found("from_date=2030-01-07") == [second, third]
    assert found("status=cancelled") == [first]
    assert found("doctor_id=1&from_date=2030-01-07&status=booked") == [second]


def test_filters_never_show_another_clinics_bookings(
    client, booking_id, other_clinic_admin_headers
):
    response = client.get("/bookings?doctor_id=1", headers=other_clinic_admin_headers)

    assert ids(response) == []


def test_invalid_filters_are_rejected(client, doctor_id, admin_headers):
    assert client.get("/doctors/1/slots?from_date=tomorrow").status_code == 422
    response = client.get("/bookings?status=lost", headers=admin_headers)
    assert response.status_code == 422
