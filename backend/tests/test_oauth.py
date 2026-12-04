import base64
import hashlib
import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import AuditLog, ConnectedAccount
from app.security import encryption
from app.security.encryption import decrypt
from app.services import oauth_service
from tests.helpers import auth_headers

API = "/api/v1"
CHANNEL = {
    "id": "UCabcdefghijklmnopqrstuv",
    "snippet": {
        "title": "Jane Vlogs",
        "customUrl": "@JaneVlogs",
        "description": "Hi! Also on https://instagram.com/jane.doe and https://twitter.com/JaneDoe. "
        "Pins: https://www.pinterest.com/janedoe/ Site: https://jane.example",
    },
}


class FakeProviders:
    """Google and LinkedIn endpoints, recording what the app sends."""

    def __init__(self):
        self.token_status = 200
        self.channels = [CHANNEL]
        self.token_requests: list[dict] = []
        self.revoked: list[str] = []
        self.calls = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        url = str(request.url)
        if url.startswith("https://oauth2.googleapis.com/token") or "linkedin.com/oauth/v2/accessToken" in url:
            self.token_requests.append({k: v[0] for k, v in parse_qs(request.content.decode()).items()})
            if self.token_status != 200:
                return httpx.Response(self.token_status, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "ya29.secret-token", "expires_in": 3599, "scope": "s1 s2"})
        if url.startswith("https://www.googleapis.com/youtube/v3/channels"):
            assert request.headers["authorization"] == "Bearer ya29.secret-token"
            assert request.url.params["mine"] == "true"
            return httpx.Response(200, json={"items": self.channels})
        if url.startswith("https://api.linkedin.com/v2/userinfo"):
            return httpx.Response(200, json={"sub": "li-123", "name": "Jane Doe"})
        if url.startswith("https://oauth2.googleapis.com/revoke") or "linkedin.com/oauth/v2/revoke" in url:
            self.revoked.append(parse_qs(request.content.decode())["token"][0])
            return httpx.Response(200)
        return httpx.Response(404)


@pytest.fixture
def providers(monkeypatch):
    fake = FakeProviders()
    settings = get_settings()
    for name, value in {
        "google_client_id": "google-client",
        "google_client_secret": "google-secret",
        "linkedin_client_id": "li-client",
        "linkedin_client_secret": "li-secret",
    }.items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(oauth_service, "http_client", lambda: httpx.Client(transport=httpx.MockTransport(fake.handler)))
    return fake


def connect(client, headers, platform="youtube"):
    res = client.post(f"{API}/oauth/{platform}/connect", headers=headers)
    assert res.status_code == 200, res.text
    return parse_qs(urlsplit(res.json()["authorization_url"]).query), res


def callback(client, platform="youtube", **params):
    res = client.get(f"{API}/oauth/{platform}/callback", params=params, follow_redirects=False)
    assert res.status_code == 302
    return parse_qs(urlsplit(res.headers["location"]).query), res.headers["location"]


def test_not_offered_without_credentials(client):
    headers = auth_headers(client)
    res = client.post(f"{API}/oauth/youtube/connect", headers=headers)
    assert res.status_code == 404 and res.json()["error"]["code"] == "oauth_not_available"
    data = {i["platform"]: i for i in client.get(f"{API}/integrations").json()}
    assert data["youtube"]["connect_available"] is False


def test_full_connect_flow(client, db, providers):
    headers = auth_headers(client)
    data = {i["platform"]: i for i in client.get(f"{API}/integrations").json()}
    assert data["youtube"]["connect_available"] is True and "Read-only" in data["youtube"]["connect_reads"]
    assert data["instagram"]["connect_available"] is False

    params, res = connect(client, headers)
    settings = get_settings()
    redirect = f"{settings.frontend_url.rstrip('/')}/api/v1/oauth/youtube/callback"
    assert params["client_id"] == ["google-client"] and params["redirect_uri"] == [redirect]
    assert params["scope"] == ["https://www.googleapis.com/auth/youtube.readonly"]
    assert params["code_challenge_method"] == ["S256"] and "access_type" not in params
    cookie = res.headers["set-cookie"]
    assert (
        "pf_oauth=" in cookie
        and "HttpOnly" in cookie
        and "Path=/api/v1/oauth" in cookie
        and "samesite=lax" in cookie.lower()
    )
    state = params["state"][0]
    raw = base64.urlsafe_b64decode(state + "==")
    user_id = client.get(f"{API}/auth/me", headers=headers).json()["id"]
    assert user_id.encode() not in raw and b'"v"' not in raw  # encrypted: no readable user id or verifier

    query, location = callback(client, code="auth-code", state=state)
    assert location.endswith("/app/integrations?connected=youtube"), location
    sent = providers.token_requests[0]
    assert sent["code"] == "auth-code" and sent["redirect_uri"] == redirect
    challenge = base64.urlsafe_b64encode(hashlib.sha256(sent["code_verifier"].encode()).digest()).rstrip(b"=").decode()
    assert params["code_challenge"] == [challenge]

    accounts = client.get(f"{API}/oauth/accounts", headers=headers).json()
    assert len(accounts) == 1
    acc = accounts[0]
    assert acc["platform"] == "youtube" and acc["username"] == "@JaneVlogs" and acc["display_name"] == "Jane Vlogs"
    assert acc["profile_url"] == "https://www.youtube.com/@janevlogs"
    assert "https://instagram.com/jane.doe" in acc["links"] and "access_token" not in str(acc)

    row = db.scalar(select(ConnectedAccount))
    assert row.access_token_encrypted != "ya29.secret-token"
    assert decrypt(row.access_token_encrypted) == "ya29.secret-token"
    assert "oauth.account_connected" in {a.action for a in db.scalars(select(AuditLog))}


def test_state_is_single_use_and_bound_to_browser(client, providers):
    headers = auth_headers(client)
    params, _ = connect(client, headers)
    state = params["state"][0]

    cookie = client.cookies.get("pf_oauth")
    client.cookies.delete("pf_oauth", path="/api/v1/oauth")
    query, _ = callback(client, code="c", state=state)  # another browser: no cookie
    assert query["oauth_error"] == ["invalid_state"]

    client.cookies.set("pf_oauth", cookie, path="/api/v1/oauth")
    assert "connected" in callback(client, code="c", state=state)[0]
    client.cookies.set("pf_oauth", cookie, path="/api/v1/oauth")
    assert callback(client, code="c", state=state)[0]["oauth_error"] == ["invalid_state"]  # replay
    assert len(providers.token_requests) == 1


def test_tampered_expired_and_cross_platform_state(client, providers, monkeypatch):
    headers = auth_headers(client)
    params, _ = connect(client, headers)
    state = params["state"][0]
    tampered = state[:-4] + ("AAAA" if not state.endswith("AAAA") else "BBBB")
    assert callback(client, code="c", state=tampered)[0]["oauth_error"] == ["invalid_state"]
    assert callback(client, "linkedin", code="c", state=state)[0]["oauth_error"] == ["invalid_state"]
    assert callback(client, code="c")[0]["oauth_error"] == ["invalid_state"]

    real_time = time.time
    monkeypatch.setattr(encryption, "time", SimpleNamespace(time=lambda: real_time() + 601))
    assert callback(client, code="c", state=state)[0]["oauth_error"] == ["invalid_state"]
    assert providers.token_requests == []


def test_declined_and_provider_failures(client, db, providers):
    headers = auth_headers(client)
    params, _ = connect(client, headers)
    assert callback(client, state=params["state"][0], error="access_denied")[0]["oauth_error"] == ["denied"]
    assert "oauth.connect_declined" in {a.action for a in db.scalars(select(AuditLog))}

    providers.token_status = 400
    params, _ = connect(client, headers)
    assert callback(client, code="bad", state=params["state"][0])[0]["oauth_error"] == ["exchange_failed"]

    providers.token_status = 200
    providers.channels = []
    params, _ = connect(client, headers)
    assert callback(client, code="c", state=params["state"][0])[0]["oauth_error"] == ["no_channel"]
    assert client.get(f"{API}/oauth/accounts", headers=headers).json() == []


def test_plan_limit_and_reconnect_updates(client, providers):
    headers = auth_headers(client)
    for code in ("a", "b"):  # reconnecting the same channel updates it; it is not a second account
        params, _ = connect(client, headers)
        callback(client, code=code, state=params["state"][0])
    params, _ = connect(client, headers, "linkedin")
    callback(client, "linkedin", code="c", state=params["state"][0])
    assert len(client.get(f"{API}/oauth/accounts", headers=headers).json()) == 2

    res = client.post(f"{API}/oauth/youtube/connect", headers=headers)  # free plan: 2 accounts
    assert res.status_code == 403 and res.json()["error"]["code"] == "plan_limit_connected_accounts"


def test_disconnect_revokes_and_deletes(client, db, providers):
    headers = auth_headers(client)
    params, _ = connect(client, headers)
    callback(client, code="c", state=params["state"][0])
    res = client.delete(f"{API}/oauth/youtube/disconnect", headers=headers)
    assert res.status_code == 200 and "tokens were deleted" in res.json()["message"]
    assert providers.revoked == ["ya29.secret-token"]
    db.expire_all()
    assert db.scalar(select(ConnectedAccount)) is None
    assert client.delete(f"{API}/oauth/youtube/disconnect", headers=headers).status_code == 404


def test_accounts_are_private(client, providers):
    alice = auth_headers(client)
    params, _ = connect(client, alice)
    callback(client, code="c", state=params["state"][0])
    client.cookies.clear()
    bob = auth_headers(client, email="bob@example.com")
    assert client.get(f"{API}/oauth/accounts", headers=bob).json() == []
    assert client.delete(f"{API}/oauth/youtube/disconnect", headers=bob).status_code == 404


def test_connected_account_feeds_discovery(client, providers, monkeypatch):
    headers = auth_headers(client)
    # As in production: the outbound throttle must cope with a source that has no platform.
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    params, _ = connect(client, headers)
    callback(client, code="c", state=params["state"][0])
    params, _ = connect(client, headers, "linkedin")
    callback(client, "linkedin", code="c", state=params["state"][0])

    consent = client.post(
        f"{API}/consent",
        headers=headers,
        json={
            "subject_relationship": "self",
            "subject_name": "Jane Doe",
            "scope": {"platforms": ["youtube", "instagram", "linkedin"]},
            "confirms_identity_or_authorization": True,
            "confirms_lawful_use": True,
        },
    ).json()["id"]
    job = client.post(
        f"{API}/discovery",
        headers=headers,
        json={"consent_id": consent, "platforms": ["youtube", "instagram", "linkedin"]},
    ).json()
    assert job["status"] == "completed", job
    steps = {s["key"]: s for s in job["steps"]}
    assert list(steps)[0] == "accounts" and steps["accounts"]["label"] == "Your connected accounts"
    assert steps["accounts"]["status"] == "completed" and steps["accounts"]["found"] == 2
    notes = " ".join(steps["accounts"]["notes"])
    assert "LinkedIn does not share its profile address" in notes
    assert "2 link(s)" in notes  # X and Pinterest links are outside the consent

    profiles = {p["platform"]: p for p in client.get(f"{API}/profiles/{job['id']}", headers=headers).json()}
    assert set(profiles) == {"youtube", "instagram"}
    assert profiles["youtube"]["ownership_status"] == "VERIFIED"
    assert profiles["youtube"]["display_name"] == "Jane Vlogs"
    assert profiles["instagram"]["ownership_status"] == "STRONG_CROSS_LINK"
    ev = profiles["instagram"]["evidence"][0]
    assert ev["evidence_type"] == "verified_account_link"
    assert ev["source_url"] == "https://www.youtube.com/@janevlogs"


def test_discovery_without_connected_accounts_has_no_accounts_step(client):
    headers = auth_headers(client)
    consent = client.post(
        f"{API}/consent",
        headers=headers,
        json={
            "subject_relationship": "self",
            "subject_name": "Jane Doe",
            "scope": {"platforms": ["youtube"]},
            "confirms_identity_or_authorization": True,
            "confirms_lawful_use": True,
        },
    ).json()["id"]
    job = client.post(
        f"{API}/discovery", headers=headers, json={"consent_id": consent, "platforms": ["youtube"]}
    ).json()
    assert [s["key"] for s in job["steps"]] == ["youtube"]
