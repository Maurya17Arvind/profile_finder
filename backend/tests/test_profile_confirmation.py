"""User confirmation: the user confirms a result is theirs, rejects it, or undoes either."""

import uuid

from sqlalchemy import select

from app.models import AuditLog, DiscoveredProfile, DiscoveryJob
from app.models.enums import Platform
from tests.helpers import auth_headers
from tests.test_discovery import API, grant, no_worker, site, start  # noqa: F401  (fixtures)

PROFILE = "https://instagram.com/jane.doe"


def finished_profile(client, headers, site):  # noqa: F811
    """A completed discovery whose website links to one Instagram profile (STRONG_CROSS_LINK)."""
    site.page = f'<html><body><a href="{PROFILE}">me</a></body></html>'
    consent = grant(client, headers, platforms=("instagram",))
    job = start(client, headers, consent, platforms=["instagram"], website_url="https://jane.example/").json()
    assert job["status"] == "completed", job
    [profile] = client.get(f"{API}/profiles/{job['id']}", headers=headers).json()
    assert profile["ownership_status"] == "STRONG_CROSS_LINK"
    assert profile["confirmation_status"] == "pending" and profile["confirmed_at"] is None
    return job, profile


def decide(client, headers, profile_id, action):
    return client.post(f"{API}/profiles/{profile_id}/{action}", headers=headers)


def test_confirm_reject_and_undo(client, site):  # noqa: F811
    headers = auth_headers(client)
    job, profile = finished_profile(client, headers, site)

    res = decide(client, headers, profile["id"], "confirm")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["ownership_status"] == "USER_CONFIRMED"
    assert body["confirmation_status"] == "confirmed" and body["confirmed_at"]

    # Rejecting a confirmed result puts back what the evidence earned, not UNCONFIRMED.
    body = decide(client, headers, profile["id"], "reject").json()
    assert body["confirmation_status"] == "rejected" and body["ownership_status"] == "STRONG_CROSS_LINK"

    body = decide(client, headers, profile["id"], "undo").json()
    assert body["confirmation_status"] == "pending" and body["ownership_status"] == "STRONG_CROSS_LINK"
    assert body["confirmed_at"] is None

    [listed] = client.get(f"{API}/profiles/{job['id']}", headers=headers).json()
    assert listed["confirmation_status"] == "pending"


def test_reject_keeps_the_evidence_category(client, site):  # noqa: F811
    headers = auth_headers(client)
    _, profile = finished_profile(client, headers, site)
    body = decide(client, headers, profile["id"], "reject").json()
    assert body["confirmation_status"] == "rejected" and body["ownership_status"] == "STRONG_CROSS_LINK"
    assert body["evidence"], "evidence is kept"


def test_repeating_a_decision_is_a_no_op(client, db, site):  # noqa: F811
    headers = auth_headers(client)
    _, profile = finished_profile(client, headers, site)
    for _ in range(3):
        assert decide(client, headers, profile["id"], "confirm").status_code == 200
    actions = db.scalars(select(AuditLog.action).where(AuditLog.action.like("profile.%"))).all()
    assert actions == ["profile.confirmed"]


def test_decisions_appear_in_recent_activity(client, site):  # noqa: F811
    headers = auth_headers(client)
    _, profile = finished_profile(client, headers, site)
    decide(client, headers, profile["id"], "confirm")
    decide(client, headers, profile["id"], "reject")
    activity = client.get(f"{API}/account/overview", headers=headers).json()["recent_activity"]
    actions = [a["action"] for a in activity]
    assert "profile.confirmed" in actions and "profile.rejected" in actions


def test_other_users_profile_is_not_found(client, site):  # noqa: F811
    owner = auth_headers(client)
    _, profile = finished_profile(client, owner, site)
    other = auth_headers(client, email="bob@example.com")
    for action in ("confirm", "reject", "undo"):
        res = decide(client, other, profile["id"], action)
        assert res.status_code == 404 and res.json()["error"]["code"] == "profile_not_found"
    assert decide(client, owner, uuid.uuid4(), "confirm").status_code == 404


def test_requires_authentication(client):
    assert client.post(f"{API}/profiles/{uuid.uuid4()}/confirm").status_code == 401


def test_cannot_decide_while_the_discovery_runs(client, db, no_worker):  # noqa: F811
    headers = auth_headers(client)
    consent = grant(client, headers, platforms=("instagram",))
    job = start(client, headers, consent, platforms=["instagram"]).json()
    assert job["status"] == "queued"
    row = db.get(DiscoveryJob, uuid.UUID(job["id"]))
    profile = DiscoveredProfile(
        job_id=row.id,
        user_id=row.user_id,
        platform=Platform.INSTAGRAM,
        username="jane.doe",
        profile_url=PROFILE,
        normalized_url=PROFILE,
        source="test",
        extra={},
    )
    db.add(profile)
    db.commit()
    res = decide(client, headers, profile.id, "confirm")
    assert res.status_code == 409 and res.json()["error"]["code"] == "job_still_running"
