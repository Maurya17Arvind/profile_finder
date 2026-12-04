"""YouTube Data API adapter, against a mocked Google API (no real key is used)."""

import time

import httpx
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.integrations import get_adapter, health, youtube
from app.integrations.base import (
    AdapterUnavailable,
    LookupRequest,
    PermanentAdapterError,
    TransientAdapterError,
)
from app.models import PlatformIntegration
from app.models.enums import IntegrationStatus, Platform
from app.services.integration_service import sync_integrations
from tests.helpers import auth_headers

API = "/api/v1"
KEY = "test-youtube-key"

JANE = {
    "id": "UCjanejanejanejanejane12",
    "snippet": {
        "title": "Jane Vlogs",
        "customUrl": "@JaneVlogs",
        "description": "My site: https://jane.example/ and Instagram https://instagram.com/janedoe.",
    },
}


class FakeYouTube:
    """Minimal ``/youtube/v3/channels`` with Google's error shapes."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.health_error: tuple[int, str] | None = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        assert request.url.host == "www.googleapis.com" and request.url.path == "/youtube/v3/channels"
        if request.headers.get("X-Goog-Api-Key") != KEY:
            return self.error(400, "badRequest", "API_KEY_INVALID")
        q = request.url.params
        if q.get("id") == youtube.HEALTH_CHANNEL_ID:
            if self.health_error:
                return self.error(*self.health_error)
            return httpx.Response(200, json={"items": [{"id": youtube.HEALTH_CHANNEL_ID}]})
        handle = q.get("forHandle", "").lower()
        if handle == "@janevlogs":
            return httpx.Response(200, json={"items": [JANE]})
        if handle == "@quota":
            return self.error(403, "quotaExceeded")
        if handle == "@busy":
            return httpx.Response(503, json={"error": {"code": 503, "errors": [{"reason": "backendError"}]}})
        return httpx.Response(200, json={"kind": "youtube#channelListResponse", "pageInfo": {"totalResults": 0}})

    @staticmethod
    def error(status: int, reason: str, detail: str | None = None) -> httpx.Response:
        err = {"code": status, "errors": [{"reason": reason}]}
        if detail:
            err["details"] = [{"reason": detail}]
        return httpx.Response(status, json={"error": err})


@pytest.fixture
def api(monkeypatch):
    fake = FakeYouTube()
    monkeypatch.setattr(get_settings(), "youtube_api_key", KEY)
    monkeypatch.setattr(youtube, "http_client", lambda settings: httpx.Client(transport=httpx.MockTransport(fake)))
    return fake


def adapter():
    return get_adapter(Platform.YOUTUBE)


def request(*usernames):
    return LookupRequest(
        subject_name="Jane", usernames=usernames, website_url=None, platforms=frozenset({Platform.YOUTUBE})
    )


# --------------------------------------------------------------------------- status
def test_without_key_nothing_is_claimed():
    settings = get_settings()
    assert settings.youtube_api_key == ""
    assert adapter().state(settings).status == IntegrationStatus.NOT_CONFIGURED
    assert adapter().check_health(settings) is None
    with pytest.raises(AdapterUnavailable):
        adapter().lookup(request("janevlogs"), None, settings)


def test_a_key_alone_is_not_enough(client, api):
    state = adapter().state(get_settings())
    assert state.status == IntegrationStatus.DEGRADED and "not been verified" in state.reason
    data = {i["platform"]: i for i in client.get(f"{API}/integrations").json()}
    assert data["youtube"]["lookup_available"] is False
    with pytest.raises(AdapterUnavailable):
        adapter().lookup(request("janevlogs"), None, get_settings())
    assert api.requests == []  # the status endpoint never calls Google


def test_passing_health_check_makes_it_available(client, api):
    rec = adapter().check_health(get_settings())
    assert rec.ok
    assert adapter().state(get_settings()).status == IntegrationStatus.AVAILABLE
    data = {i["platform"]: i for i in client.get(f"{API}/integrations").json()}
    assert data["youtube"]["status"] == "available" and data["youtube"]["lookup_available"] is True
    # The key travels in a header only, so it cannot end up in any URL or access log.
    req = api.requests[0]
    assert KEY not in str(req.url) and req.headers["X-Goog-Api-Key"] == KEY
    assert req.url.params["part"] == "id"


@pytest.mark.parametrize(
    ("error", "status", "reason"),
    [
        ((403, "quotaExceeded"), IntegrationStatus.DEGRADED, youtube.REASON_QUOTA),
        ((403, "accessNotConfigured"), IntegrationStatus.NOT_CONFIGURED, youtube.REASON_NOT_ENABLED),
        ((403, "ipRefererBlocked"), IntegrationStatus.NOT_CONFIGURED, youtube.REASON_RESTRICTED),
        ((500, "backendError"), IntegrationStatus.DEGRADED, youtube.REASON_UNREACHABLE),
    ],
)
def test_failed_health_check_is_reported_honestly(api, error, status, reason):
    api.health_error = error
    assert adapter().check_health(get_settings()).ok is False
    state = adapter().state(get_settings())
    assert (state.status, state.reason) == (status, reason)


def test_rejected_key(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "youtube_api_key", "wrong-key")
    adapter().check_health(get_settings())
    state = adapter().state(get_settings())
    assert state.status == IntegrationStatus.NOT_CONFIGURED and state.reason == youtube.REASON_BAD_KEY
    assert "wrong-key" not in state.reason


def test_unreachable_api_is_temporary(monkeypatch):
    def down(request):
        raise httpx.ConnectError("no route", request=request)

    monkeypatch.setattr(get_settings(), "youtube_api_key", KEY)
    monkeypatch.setattr(youtube, "http_client", lambda s: httpx.Client(transport=httpx.MockTransport(down)))
    adapter().check_health(get_settings())
    assert adapter().state(get_settings()).status == IntegrationStatus.DEGRADED


def test_prepare_rechecks_only_when_stale(api, monkeypatch):
    settings = get_settings()
    adapter().prepare(settings)
    adapter().prepare(settings)
    assert len(api.requests) == 1  # fresh result reused
    real = time.time
    monkeypatch.setattr(health.time, "time", lambda: real() + youtube.RECHECK_OK_SECONDS + 1)
    adapter().prepare(settings)
    assert len(api.requests) == 2


def test_sync_runs_health_checks(db, api):
    sync_integrations(db)
    db.commit()
    rows = {r.platform: r for r in db.scalars(select(PlatformIntegration))}
    assert rows[Platform.YOUTUBE].status == IntegrationStatus.AVAILABLE
    assert rows[Platform.INSTAGRAM].status == IntegrationStatus.REQUIRES_APPROVAL


# --------------------------------------------------------------------------- lookup
def test_lookup_by_handle(api):
    adapter().check_health(get_settings())
    result = adapter().lookup(request("@JaneVlogs", "janevlogs", "nobody_here", "x!"), None, get_settings())
    assert len(result.profiles) == 1
    found = result.profiles[0]
    assert found.ref.url == "https://www.youtube.com/@janevlogs" and found.ref.username == "@JaneVlogs"
    assert found.display_name == "Jane Vlogs"
    assert found.evidence_type == "official_api_match" and found.source == "youtube_data_api"
    assert found.details == {
        "channel_id": "UCjanejanejanejanejane12",
        "links": ["https://jane.example/", "https://instagram.com/janedoe"],
    }
    assert any("@nobody_here" in n for n in result.notes)
    assert any("Not checked: x!" in n for n in result.notes)
    handles = [r.url.params.get("forHandle") for r in api.requests if "forHandle" in r.url.params]
    assert handles == ["@janevlogs", "@nobody_here"]  # duplicates and invalid handles cost no quota


def test_lookup_needs_usernames(api):
    adapter().check_health(get_settings())
    with pytest.raises(AdapterUnavailable):
        adapter().lookup(request(), None, get_settings())


def test_quota_during_lookup_is_permanent_and_updates_status(api):
    adapter().check_health(get_settings())
    with pytest.raises(PermanentAdapterError) as exc:
        adapter().lookup(request("quota"), None, get_settings())
    assert exc.value.message == youtube.REASON_QUOTA
    assert adapter().state(get_settings()).status == IntegrationStatus.DEGRADED


def test_server_error_during_lookup_is_transient(api):
    adapter().check_health(get_settings())
    with pytest.raises(TransientAdapterError):
        adapter().lookup(request("busy"), None, get_settings())


# --------------------------------------------------------------------------- discovery
def test_discovery_finds_channel_but_does_not_claim_ownership(client, api):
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
    # No health result yet: the worker checks the key before the lookup.
    job = client.post(
        f"{API}/discovery",
        headers=headers,
        json={"consent_id": consent, "platforms": ["youtube"], "usernames": ["JaneVlogs", "nobody_here"]},
    ).json()
    assert job["status"] == "completed", job
    step = {s["key"]: s for s in job["steps"]}["youtube"]
    assert step["status"] == "completed" and step["found"] == 1
    assert any("@nobody_here" in n for n in step["notes"])

    [profile] = client.get(f"{API}/profiles/{job['id']}", headers=headers).json()
    assert profile["profile_url"] == "https://www.youtube.com/@janevlogs"
    # A matching handle is evidence, not proof: the user has to confirm it (or connect the account).
    assert profile["ownership_status"] == "UNCONFIRMED"
    types = {e["evidence_type"] for e in profile["evidence"]}
    assert types == {"official_api_match", "user_supplied_username"}
