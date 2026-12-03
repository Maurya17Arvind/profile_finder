from sqlalchemy import select

from app.models import AuditLog
from tests.helpers import XHR, auth_headers, login

API = "/api/v1/auth"


# --------------------------------------------------------------------- profile
def test_update_profile_normalises_name_and_audits(client, db):
    headers = auth_headers(client)
    res = client.patch(f"{API}/me", headers=headers, json={"full_name": "  Alice   Q.  Example "})
    assert res.status_code == 200, res.text
    assert res.json()["full_name"] == "Alice Q. Example"
    assert client.get(f"{API}/me", headers=headers).json()["full_name"] == "Alice Q. Example"
    assert db.scalar(select(AuditLog).where(AuditLog.action == "account.profile_updated")) is not None


def test_update_profile_validation_and_auth(client):
    assert client.patch(f"{API}/me", json={"full_name": "Alice"}).status_code == 401
    headers = auth_headers(client)
    assert client.patch(f"{API}/me", headers=headers, json={"full_name": " a "}).status_code == 422
    # E-mail and role are not editable through this endpoint.
    res = client.patch(f"{API}/me", headers=headers, json={"full_name": "Alice", "email": "x@y.com", "role": "admin"})
    assert res.status_code == 200 and res.json()["email"] == "alice@example.com" and res.json()["role"] == "user"


# --------------------------------------------------------------------- sessions
def test_revoke_other_session_keeps_current(client):
    headers = auth_headers(client)
    current_cookie = client.cookies.get("pf_refresh")
    login(client)  # a second device
    client.cookies.clear()
    client.cookies.set("pf_refresh", current_cookie)

    sessions = client.get(f"{API}/sessions", headers=headers).json()
    assert len(sessions) == 2
    other = next(s for s in sessions if not s["current"])

    res = client.delete(f"{API}/sessions/{other['id']}", headers=headers)
    assert res.status_code == 200 and res.json()["message"] == "Device signed out"
    remaining = client.get(f"{API}/sessions", headers=headers).json()
    assert [s["current"] for s in remaining] == [True]
    # The current device can still refresh.
    assert client.post(f"{API}/refresh", headers=XHR).status_code == 200


def test_revoke_current_session_clears_cookie(client):
    headers = auth_headers(client)
    current = client.get(f"{API}/sessions", headers=headers).json()[0]
    res = client.delete(f"{API}/sessions/{current['id']}", headers=headers)
    assert res.json()["message"] == "Signed out of this device"
    assert "pf_refresh" in res.headers.get("set-cookie", "")
    assert client.post(f"{API}/refresh", headers=XHR).status_code == 401


def test_cannot_revoke_another_users_session(client):
    alice = auth_headers(client)
    alice_session = client.get(f"{API}/sessions", headers=alice).json()[0]["id"]
    client.cookies.clear()
    bob = auth_headers(client, email="bob@example.com")
    assert client.delete(f"{API}/sessions/{alice_session}", headers=bob).status_code == 404
    # Unknown and already-revoked ids are also 404.
    assert client.delete(f"{API}/sessions/00000000-0000-0000-0000-000000000000", headers=bob).status_code == 404


# --------------------------------------------------------------------- MFA setup
def test_mfa_setup_returns_qr_code_svg(client):
    headers = auth_headers(client)
    body = client.post(f"{API}/mfa/setup", headers=headers).json()
    assert body["otpauth_uri"].startswith("otpauth://totp/")
    assert body["qr_svg"].startswith("data:image/svg+xml")
