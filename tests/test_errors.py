import pytest


@pytest.mark.parametrize(
    "path",
    [
        "/doctors/99999999999/slots",  # larger than the id column can hold
        "/doctors?specialty=a%00b",  # PostgreSQL text can't contain this character
    ],
)
def test_value_the_database_cannot_hold_returns_422(client, path):
    response = client.get(path)

    assert response.status_code == 422
    assert response.json()["detail"] == "The request contains an invalid value"
