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
