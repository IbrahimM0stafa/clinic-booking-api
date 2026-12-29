"""Browsers only let a website call the API if the API allows that website (CORS)."""

ALLOWED = "https://web.example.com"  # set in conftest.py
ALLOW_ORIGIN = "access-control-allow-origin"


def ask_permission(client, origin: str, method: str = "POST"):
    """The "preflight" request that a browser sends before the real one."""
    return client.options(
        "/bookings",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )


def test_our_website_may_call_the_api(client):
    for method in ["GET", "POST", "DELETE"]:
        response = ask_permission(client, ALLOWED, method)

        assert response.status_code == 200
        assert response.headers[ALLOW_ORIGIN] == ALLOWED


def test_other_websites_may_not_call_the_api(client):
    response = ask_permission(client, "https://evil.example.com")

    assert response.status_code == 400
    assert ALLOW_ORIGIN not in response.headers


def test_our_website_can_read_errors(client):
    # Without the header on errors, the website couldn't tell a 401 from no internet.
    response = client.get("/auth/me", headers={"Origin": ALLOWED})

    assert response.status_code == 401
    assert response.headers[ALLOW_ORIGIN] == ALLOWED


def test_our_website_can_read_how_long_to_wait(client):
    # Browsers hide most headers from a website unless the API lists them.
    response = client.get("/clinics", headers={"Origin": ALLOWED})

    assert response.headers["access-control-expose-headers"] == "Retry-After"
