import re

from app.services import email as mailer

XHR = {"X-Requested-With": "XMLHttpRequest"}
PASSWORD = "Correct-horse-42"


def last_token(kind: str) -> str:
    """Extract the token from the most recent e-mail link of a kind (verify-email / reset-password)."""
    for msg in reversed(mailer.outbox):
        m = re.search(rf"/auth/{kind}\?token=([\w\-\.]+)", msg.text)
        if m:
            return m.group(1)
    raise AssertionError(f"no {kind} e-mail found")


def register(client, email="alice@example.com", name="Alice Example", password=PASSWORD):
    return client.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
            "accept_terms": True,
        },
    )


def register_and_verify(client, email="alice@example.com", name="Alice Example", password=PASSWORD):
    assert register(client, email, name, password).status_code == 201
    assert client.post("/api/v1/auth/verify-email", json={"token": last_token("verify-email")}).status_code == 200


def login(client, email="alice@example.com", password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def auth_headers(client, email="alice@example.com", password=PASSWORD) -> dict:
    """Register, verify and log in; return Authorization headers."""
    register_and_verify(client, email, password=password)
    res = login(client, email, password)
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}
