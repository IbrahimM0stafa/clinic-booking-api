def test_creating_a_past_slot_returns_409(client):
    doctor = client.post("/doctors", json={"name": "Dr. Mona", "specialty": "Dentist"})

    response = client.post(
        f"/doctors/{doctor.json()['id']}/slots",
        json={
            "starts_at": "2020-01-06T10:00:00+02:00",
            "ends_at": "2020-01-06T10:30:00+02:00",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Slot must be in the future"


def test_past_slot_is_not_listed_as_free(client, past_slot_id):
    response = client.get("/doctors/1/slots")

    assert response.status_code == 200
    assert response.json() == []
