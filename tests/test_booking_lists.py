def test_patient_sees_their_own_bookings(client, booking_id, patient_headers):
    bookings = client.get("/bookings/mine", headers=patient_headers).json()["items"]

    assert len(bookings) == 1
    assert bookings[0].pop("created_at")
    assert bookings[0] == {
        "id": booking_id,
        "status": "booked",
        "slot_id": 1,
        "starts_at": "2030-01-06T08:00:00Z",  # 10:00 in Cairo
        "ends_at": "2030-01-06T08:30:00Z",
        "clinic_name": "Nile Clinic",
        "clinic_timezone": "Africa/Cairo",
        "doctor_id": 1,
        "doctor_name": "mona",
        "patient_name": "patient",
        "patient_phone": "+201000000000",
    }


def test_cancelled_booking_stays_in_the_list(client, booking_id, patient_headers):
    client.post(f"/bookings/{booking_id}/cancel", headers=patient_headers)

    bookings = client.get("/bookings/mine", headers=patient_headers).json()["items"]
    assert [booking["status"] for booking in bookings] == ["cancelled"]


def test_patient_does_not_see_other_patients_bookings(
    client, booking_id, other_patient_headers
):
    assert (
        client.get("/bookings/mine", headers=other_patient_headers).json()["items"]
        == []
    )


def test_admin_sees_the_clinics_bookings(client, booking_id, admin_headers):
    bookings = client.get("/bookings", headers=admin_headers).json()["items"]

    assert [booking["id"] for booking in bookings] == [booking_id]


def test_admin_does_not_see_another_clinics_bookings(
    client, booking_id, other_clinic_admin_headers
):
    response = client.get("/bookings", headers=other_clinic_admin_headers)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_doctor_sees_booked_and_free_slots(
    client, booking_id, patient_headers, doctor_headers
):
    client.post(
        "/slots",
        json={
            "starts_at": "2030-01-06T09:00:00+02:00",
            "ends_at": "2030-01-06T09:30:00+02:00",
        },
        headers=doctor_headers,
    )

    schedule = client.get("/schedule", headers=doctor_headers).json()

    # In order of time: the free slot at 9:00, then the booked one at 10:00.
    assert schedule == [
        {
            "slot_id": 2,
            "starts_at": "2030-01-06T07:00:00Z",
            "ends_at": "2030-01-06T07:30:00Z",
            "booking_id": None,
            "patient_name": None,
            "patient_phone": None,
        },
        {
            "slot_id": 1,
            "starts_at": "2030-01-06T08:00:00Z",
            "ends_at": "2030-01-06T08:30:00Z",
            "booking_id": booking_id,
            "patient_name": "patient",
            "patient_phone": "+201000000000",
        },
    ]


def test_slot_is_shown_once_after_a_cancelled_booking(
    client, slot_id, booking_id, patient_headers, other_patient_headers, doctor_headers
):
    client.post(f"/bookings/{booking_id}/cancel", headers=patient_headers)

    schedule = client.get("/schedule", headers=doctor_headers).json()
    assert [item["booking_id"] for item in schedule] == [None]

    client.post("/bookings", json={"slot_id": slot_id}, headers=other_patient_headers)

    schedule = client.get("/schedule", headers=doctor_headers).json()
    assert [item["patient_name"] for item in schedule] == ["other-patient"]


def test_doctor_does_not_see_a_colleagues_schedule(
    client, booking_id, second_doctor_headers
):
    assert client.get("/schedule", headers=second_doctor_headers).json() == []


def test_each_list_is_only_for_its_role(
    client, patient_headers, doctor_headers, admin_headers, owner_headers
):
    allowed = {
        "/bookings/mine": patient_headers,
        "/schedule": doctor_headers,
        "/bookings": admin_headers,
    }
    everyone = [patient_headers, doctor_headers, admin_headers, owner_headers]

    for path, allowed_headers in allowed.items():
        assert client.get(path).status_code == 401
        for headers in everyone:
            expected = 200 if headers == allowed_headers else 403
            assert client.get(path, headers=headers).status_code == expected
