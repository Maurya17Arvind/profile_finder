"""End-to-end API flows against real PostgreSQL as the restricted RLS role.

Proves the application sets tenant/system context correctly everywhere it touches the
database (a missing context would make RLS hide rows and break these flows).
"""

import os
import uuid

import pytest
from sqlalchemy import create_engine, text

from app.core.database import SessionLocal, engine
from tests.helpers import XHR, last_token, login, register

OWNER_URL = os.getenv("PG_TEST_OWNER_URL")
APP_URL = os.getenv("PG_TEST_APP_URL")

pytestmark = pytest.mark.skipif(not (OWNER_URL and APP_URL), reason="PostgreSQL test URLs not configured")


@pytest.fixture(autouse=True)
def _reset_db():  # override SQLite reset
    from app.core.rate_limit import get_limiter
    from app.services import email as mailer

    mailer.outbox.clear()
    get_limiter().reset()
    yield


@pytest.fixture
def pg_client():
    from fastapi.testclient import TestClient

    from app.main import app

    pg_engine = create_engine(APP_URL)
    SessionLocal.configure(bind=pg_engine)
    emails: list[str] = []
    try:
        with TestClient(app) as c:
            c.emails = emails
            yield c
    finally:
        SessionLocal.configure(bind=engine)
        pg_engine.dispose()
        owner = create_engine(OWNER_URL)
        with owner.begin() as conn:
            conn.execute(text("SET LOCAL app.allow_ledger_purge = 'on'"))
            ids = [r[0] for r in conn.execute(text("SELECT id FROM users WHERE email = ANY(:e)"), {"e": emails})]
            ids += [uuid.UUID(i) for i in getattr(c, "user_ids", [])]
            if ids:
                for table in (
                    "discovery_jobs",
                    "consent_records",
                    "deletion_requests",
                    "subscriptions",
                    "user_sessions",
                ):
                    conn.execute(text(f"DELETE FROM {table} WHERE user_id = ANY(:ids)"), {"ids": ids})
                conn.execute(text("DELETE FROM audit_logs WHERE subject_user_id = ANY(:ids)"), {"ids": ids})
                conn.execute(text("DELETE FROM users WHERE id = ANY(:ids)"), {"ids": ids})
        owner.dispose()


def _new_user(client) -> tuple[str, dict]:
    email = f"pg-{uuid.uuid4().hex[:10]}@example.com"
    client.emails.append(email)
    assert register(client, email=email).status_code == 201
    assert client.post("/api/v1/auth/verify-email", json={"token": last_token("verify-email")}).status_code == 200
    res = login(client, email=email)
    assert res.status_code == 200, res.text
    client.user_ids = [*getattr(client, "user_ids", []), res.json()["user"]["id"]]
    return email, {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_full_auth_flow_on_postgres(pg_client):
    email, headers = _new_user(pg_client)
    assert pg_client.get("/api/v1/auth/me", headers=headers).json()["email"] == email
    assert pg_client.post("/api/v1/auth/refresh", headers=XHR).status_code == 200
    assert pg_client.post("/api/v1/auth/forgot-password", json={"email": email}).status_code == 202
    assert pg_client.post("/api/v1/auth/logout", headers=XHR).status_code == 200


def test_failed_login_counter_persists_on_postgres(pg_client):
    email, _ = _new_user(pg_client)
    assert login(pg_client, email=email, password="Wrong-password-1").status_code == 401
    owner = create_engine(OWNER_URL)
    with owner.connect() as conn:
        count = conn.execute(text("SELECT failed_login_count FROM users WHERE email = :e"), {"e": email}).scalar()
    owner.dispose()
    assert count == 1


CONSENT = {
    "subject_relationship": "self",
    "subject_name": "PG Tester",
    "scope": {"platforms": ["youtube"]},
    "confirms_identity_or_authorization": True,
    "confirms_lawful_use": True,
}


def test_consent_revoke_and_isolation_on_postgres(pg_client):
    _, alice = _new_user(pg_client)
    _, bob = _new_user(pg_client)
    consent = pg_client.post("/api/v1/consent", headers=alice, json=CONSENT)
    assert consent.status_code == 201
    cid = consent.json()["id"]
    # Bob cannot see or revoke Alice's consent (RLS + application checks).
    assert pg_client.get("/api/v1/consent", headers=bob).json()["active"] == []
    assert pg_client.post("/api/v1/privacy/revoke", headers=bob, json={"consent_id": cid}).status_code == 404
    res = pg_client.post("/api/v1/privacy/revoke", headers=alice, json={"consent_id": cid, "delete_data": True})
    assert res.status_code == 200, res.text
    assert pg_client.get("/api/v1/consent", headers=alice).json()["active"] == []


def test_account_deletion_redacts_ledger_on_postgres(pg_client):
    _, headers = _new_user(pg_client)
    assert pg_client.post("/api/v1/consent", headers=headers, json=CONSENT).status_code == 201
    res = pg_client.post(
        "/api/v1/privacy/deletion-requests", headers=headers, json={"scope": "account", "password": "Correct-horse-42"}
    )
    assert res.status_code == 201 and res.json()["status"] == "completed", res.text
    uid = pg_client.user_ids[-1]
    owner = create_engine(OWNER_URL)
    with owner.connect() as conn:
        names = (
            conn.execute(text("SELECT subject_name FROM consent_records WHERE user_id = :u"), {"u": uid})
            .scalars()
            .all()
        )
        status = conn.execute(text("SELECT status FROM users WHERE id = :u"), {"u": uid}).scalar()
    owner.dispose()
    assert names and all(n is None for n in names)
    assert status == "deleted"


def test_dashboard_overview_on_postgres(pg_client):
    _, alice = _new_user(pg_client)
    grant = {
        "subject_relationship": "self",
        "subject_name": "Alice Example",
        "scope": {"platforms": ["youtube"], "allow_photo_analysis": False},
        "confirms_identity_or_authorization": True,
        "confirms_lawful_use": True,
    }
    assert pg_client.post("/api/v1/consent", headers=alice, json=grant).status_code == 201
    _, bob = _new_user(pg_client)

    a = pg_client.get("/api/v1/account/overview", headers=alice).json()
    b = pg_client.get("/api/v1/account/overview", headers=bob).json()
    assert a["stats"]["active_consents"] == 1 and a["plan"]["plan_id"] == "free"
    assert a["security"]["active_sessions"] == 1
    assert a["recent_activity"][0]["action"] == "consent.granted"
    assert b["stats"]["active_consents"] == 0
    assert all(x["action"] != "consent.granted" for x in b["recent_activity"])


def test_email_change_on_postgres(pg_client):
    """Confirm runs unauthenticated (tenant from the token) and checks uniqueness across
    tenants (system context); both must work as the restricted RLS role."""
    import re

    from app.services import email as mailer

    email, headers = _new_user(pg_client)
    other, _ = _new_user(pg_client)
    new = f"pg-new-{uuid.uuid4().hex[:8]}@example.com"
    pg_client.emails.append(new)

    # Taken address: same 202, no link.
    change = "/api/v1/auth/email-change"
    taken = pg_client.post(change, headers=headers, json={"new_email": other, "password": "Correct-horse-42"})
    assert taken.status_code == 202
    assert not any("confirm-email-change" in m.text for m in mailer.outbox if m.to == other)

    res = pg_client.post(change, headers=headers, json={"new_email": new, "password": "Correct-horse-42"})
    assert res.status_code == 202, res.text
    token = next(
        re.search(r"confirm-email-change\?token=([\w\-.]+)", m.text).group(1)
        for m in reversed(mailer.outbox)
        if m.to == new
    )
    pg_client.cookies.clear()
    assert pg_client.post("/api/v1/auth/email-change/confirm", json={"token": token}).status_code == 200
    assert pg_client.post("/api/v1/auth/login", json={"email": new, "password": "Correct-horse-42"}).status_code == 200
    old_login = pg_client.post("/api/v1/auth/login", json={"email": email, "password": "Correct-horse-42"})
    assert old_login.status_code == 401


def test_discovery_worker_on_postgres(pg_client, monkeypatch):
    """The orchestrator claims the job in system context and then runs as the job owner;
    under the restricted RLS role every write (events, profiles, evidence) must succeed,
    and another tenant must see nothing."""
    from app.services import integration_service
    from tests.test_discovery import Site

    site = Site()
    monkeypatch.setattr(integration_service, "make_fetcher", site.factory)

    _, headers = _new_user(pg_client)
    consent = pg_client.post(
        "/api/v1/consent", headers=headers, json={**CONSENT, "scope": {"platforms": ["instagram", "x", "youtube"]}}
    ).json()["id"]
    res = pg_client.post(
        "/api/v1/discovery",
        headers=headers,
        json={
            "consent_id": consent,
            "platforms": ["instagram", "x", "youtube"],
            "website_url": "https://jane.example/",
        },
    )
    assert res.status_code == 202, res.text
    job = res.json()
    assert job["status"] == "completed", job
    profiles = pg_client.get(f"/api/v1/profiles/{job['id']}", headers=headers).json()
    assert len(profiles) == 3 and all(p["ownership_status"] == "STRONG_CROSS_LINK" for p in profiles)

    pg_client.cookies.clear()
    _, other = _new_user(pg_client)
    assert pg_client.get(f"/api/v1/profiles/{job['id']}", headers=other).status_code == 404
    assert pg_client.delete(f"/api/v1/discovery/{job['id']}", headers=headers).status_code == 200


def test_oauth_connect_on_postgres(pg_client, monkeypatch):
    """The callback is unauthenticated: it must scope itself to the user from the state
    and write the connected account under the restricted RLS role."""
    from urllib.parse import parse_qs, urlsplit

    import httpx

    from app.core.config import get_settings
    from app.services import oauth_service
    from tests.test_oauth import FakeProviders

    fake = FakeProviders()
    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "g")
    monkeypatch.setattr(settings, "google_client_secret", "s")
    monkeypatch.setattr(oauth_service, "http_client", lambda: httpx.Client(transport=httpx.MockTransport(fake.handler)))

    _, headers = _new_user(pg_client)
    url = pg_client.post("/api/v1/oauth/youtube/connect", headers=headers).json()["authorization_url"]
    state = parse_qs(urlsplit(url).query)["state"][0]
    res = pg_client.get("/api/v1/oauth/youtube/callback", params={"code": "c", "state": state}, follow_redirects=False)
    assert res.headers["location"].endswith("connected=youtube"), res.headers["location"]
    accounts = pg_client.get("/api/v1/oauth/accounts", headers=headers).json()
    assert [a["username"] for a in accounts] == ["@JaneVlogs"]
    assert pg_client.delete("/api/v1/oauth/youtube/disconnect", headers=headers).status_code == 200
