import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select, update

from app.agents.orchestrator import Orchestrator, RetryLater
from app.integrations.safe_http import SafeFetcher
from app.models import AuditLog, ConnectedAccount, ConsentRecord, DiscoveredProfile, DiscoveryJob, User
from app.models.enums import JobStatus, OwnershipStatus, Platform
from app.services import discovery_service, integration_service
from tests.helpers import auth_headers, register

API = "/api/v1"
PUBLIC_IP = "93.184.215.14"
PAGE = """<html><body>
<a href="https://instagram.com/Jane.Doe">Instagram</a>
<a rel="me" href="https://twitter.com/JaneDoe">X</a>
<a href="https://www.youtube.com/@JaneVlogs">YouTube</a>
<a href="https://www.tiktok.com/@jane">TikTok (not consented)</a>
</body></html>"""


class Site:
    """A fake public website served through the real SafeFetcher."""

    def __init__(self):
        self.page = PAGE
        self.status = 200
        self.calls = 0
        self.error: Exception | None = None

    def handler(self, request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        self.calls += 1
        if self.error is not None:
            raise self.error
        return httpx.Response(self.status, text=self.page, headers={"content-type": "text/html"})

    def factory(self, settings):  # noqa: ARG002
        return SafeFetcher(
            user_agent="test",
            resolver=lambda host, port: [PUBLIC_IP],  # noqa: ARG005
            transport=httpx.MockTransport(self.handler),
        )


@pytest.fixture
def site(monkeypatch):
    s = Site()
    monkeypatch.setattr(integration_service, "make_fetcher", s.factory)
    monkeypatch.setattr("app.agents.platform_agent.time.sleep", lambda _: None)
    return s


@pytest.fixture
def no_worker(monkeypatch):
    """Keep jobs queued: nothing is dispatched to a worker."""
    sent = []
    monkeypatch.setattr(discovery_service, "dispatch", lambda db, job: sent.append(job.id) or True)
    return sent


def grant(client, headers, platforms=("instagram", "x", "youtube")):
    res = client.post(
        f"{API}/consent",
        headers=headers,
        json={
            "subject_relationship": "self",
            "subject_name": "Jane Doe",
            "scope": {"platforms": list(platforms)},
            "confirms_identity_or_authorization": True,
            "confirms_lawful_use": True,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def start(client, headers, consent_id, **body):
    payload = {"consent_id": consent_id, "platforms": ["instagram", "x", "youtube"], **body}
    return client.post(f"{API}/discovery", headers=headers, json=payload)


# --------------------------------------------------------------------------- happy paths


def test_full_discovery_with_website(client, db, site):
    headers = auth_headers(client)
    consent = grant(client, headers)
    res = start(client, headers, consent, website_url="jane.example", usernames=["@JaneDoe", "janedoe"])
    assert res.status_code == 202, res.text
    job = res.json()
    # Eager worker in tests: the job has already run.
    assert job["status"] == "completed", job
    assert job["website_url"] == "https://jane.example"
    assert job["usernames"] == ["@JaneDoe"]
    steps = {s["key"]: s for s in job["steps"]}
    assert list(steps) == ["website", "instagram", "x", "youtube"]
    assert steps["website"]["status"] == "completed" and steps["website"]["found"] == 3
    assert any("1 link(s)" in n for n in steps["website"]["notes"])  # TikTok link ignored
    assert {steps[p]["status"] for p in ("instagram", "x", "youtube")} == {"unavailable"}
    assert "App Review" in steps["instagram"]["message"]
    assert job["profiles_found"] == 3
    types = [e["event_type"] for e in job["events"]]
    assert types[:2] == ["job.created", "job.started"] and types[-1] == "job.completed"
    assert "verification.completed" in types

    profiles = client.get(f"{API}/profiles/{job['id']}", headers=headers).json()
    by_platform = {p["platform"]: p for p in profiles}
    assert set(by_platform) == {"instagram", "x", "youtube"}
    assert all(p["ownership_status"] == "STRONG_CROSS_LINK" for p in profiles)
    x = by_platform["x"]
    assert x["profile_url"] == "https://x.com/janedoe"
    assert {e["evidence_type"] for e in x["evidence"]} == {"website_link", "user_supplied_username"}
    assert x["evidence"][0]["source_url"] == "https://jane.example"
    assert not db.scalar(select(DiscoveredProfile).where(DiscoveredProfile.platform == Platform.TIKTOK))

    listed = client.get(f"{API}/discovery", headers=headers).json()
    assert [j["id"] for j in listed] == [job["id"]] and listed[0]["profiles_found"] == 3
    assert "discovery.job_created" in {a.action for a in db.scalars(select(AuditLog))}


def test_without_website_nothing_is_invented(client, site):
    headers = auth_headers(client)
    consent = grant(client, headers)
    job = start(client, headers, consent, usernames=["janedoe"]).json()
    assert job["status"] == "completed"
    assert job["profiles_found"] == 0
    assert all(s["status"] == "unavailable" for s in job["steps"])
    assert site.calls == 0


def test_website_failure_marks_job_failed_and_blocked_robots_is_explained(client, site):
    headers = auth_headers(client)
    consent = grant(client, headers)
    site.status = 404
    job = start(client, headers, consent, website_url="https://jane.example/").json()
    assert job["status"] == "failed"
    assert job["steps"][0]["status"] == "failed" and "404" in job["steps"][0]["message"]
    assert job["events"][-1]["level"] == "error"


def test_verified_when_matching_connected_account(client, db, site):
    headers = auth_headers(client)
    user = db.scalar(select(User))
    db.add(
        ConnectedAccount(user_id=user.id, platform=Platform.INSTAGRAM, external_account_id="17841", username="jane.doe")
    )
    db.commit()
    consent = grant(client, headers)
    job = start(client, headers, consent, website_url="https://jane.example/").json()
    profiles = {p["platform"]: p for p in client.get(f"{API}/profiles/{job['id']}", headers=headers).json()}
    assert profiles["instagram"]["ownership_status"] == OwnershipStatus.VERIFIED
    assert "oauth_connection" in {e["evidence_type"] for e in profiles["instagram"]["evidence"]}
    assert profiles["x"]["ownership_status"] == OwnershipStatus.STRONG_CROSS_LINK


# --------------------------------------------------------------------------- validation


def test_request_validation(client, site):  # noqa: ARG001
    headers = auth_headers(client)
    consent = grant(client, headers, platforms=("instagram", "x"))

    res = start(client, headers, consent)  # youtube not in consent scope
    assert res.status_code == 403 and res.json()["error"]["code"] == "consent_scope_exceeded"
    assert start(client, headers, str(uuid.uuid4()), platforms=["x"]).status_code == 404

    for bad in ("http://localhost/", "http://127.0.0.1/", "ftp://jane.example/", "http://jane.example:8080/"):
        res = start(client, headers, consent, platforms=["x"], website_url=bad)
        assert res.status_code == 422, bad
        assert res.json()["error"]["details"][0]["field"] == "website_url"

    assert start(client, headers, consent, platforms=["website"]).status_code == 422
    assert start(client, headers, consent, platforms=["x"], usernames=["bad name!"]).status_code == 422
    assert start(client, headers, consent, platforms=[]).status_code == 422


def test_unverified_user_cannot_start(client):
    register(client)
    login = client.post(f"{API}/auth/login", json={"email": "alice@example.com", "password": "Correct-horse-42"})
    assert login.status_code == 403  # unverified users cannot sign in at all


def test_plan_limits(client, no_worker):  # noqa: ARG001
    headers = auth_headers(client)
    consent = grant(client, headers, platforms=("instagram", "x", "youtube", "reddit"))
    res = start(client, headers, consent, platforms=["instagram", "x", "youtube", "reddit"])
    assert res.status_code == 403 and res.json()["error"]["code"] == "plan_limit_platforms"

    assert start(client, headers, consent).status_code == 202
    assert start(client, headers, consent).status_code == 202
    res = start(client, headers, consent)
    assert res.status_code == 409 and res.json()["error"]["code"] == "too_many_active_jobs"


def test_monthly_quota(client, site):  # noqa: ARG001
    headers = auth_headers(client)
    consent = grant(client, headers)
    for _ in range(3):  # free plan: 3 per month
        assert start(client, headers, consent).status_code == 202
    res = start(client, headers, consent)
    assert res.status_code == 403 and res.json()["error"]["code"] == "plan_limit_jobs"


def test_idempotency_key(client, no_worker):
    headers = auth_headers(client)
    consent = grant(client, headers)
    first = start(client, headers, consent, idempotency_key="key-12345678")
    again = client.post(
        f"{API}/discovery",
        headers={**headers, "Idempotency-Key": "key-12345678"},
        json={"consent_id": consent, "platforms": ["x"]},
    )
    assert first.status_code == 202 and again.status_code == 200
    assert first.json()["id"] == again.json()["id"]
    assert len(no_worker) == 1


# --------------------------------------------------------------------------- cancel / delete / isolation


def test_cancel_and_delete(client, db, site, no_worker):  # noqa: ARG001
    headers = auth_headers(client)
    consent = grant(client, headers)
    job = start(client, headers, consent).json()
    assert job["status"] == "queued"

    res = client.post(f"{API}/discovery/{job['id']}/cancel", headers=headers)
    assert res.status_code == 200 and res.json()["status"] == "cancelled"
    assert client.post(f"{API}/discovery/{job['id']}/cancel", headers=headers).status_code == 409

    # A task that arrives after cancellation does nothing.
    Orchestrator().run(uuid.UUID(job["id"]), task_id="late-task")
    assert client.get(f"{API}/discovery/{job['id']}", headers=headers).json()["status"] == "cancelled"

    assert client.delete(f"{API}/discovery/{job['id']}", headers=headers).status_code == 200
    assert client.get(f"{API}/discovery/{job['id']}", headers=headers).status_code == 404
    assert client.get(f"{API}/profiles/{job['id']}", headers=headers).status_code == 404
    actions = {a.action for a in db.scalars(select(AuditLog))}
    assert {"discovery.job_cancelled", "discovery.job_deleted"} <= actions


def test_delete_removes_results(client, db, site):  # noqa: ARG001
    headers = auth_headers(client)
    job = start(client, headers, grant(client, headers), website_url="https://jane.example/").json()
    assert db.scalar(select(DiscoveredProfile)) is not None
    assert client.delete(f"{API}/discovery/{job['id']}", headers=headers).status_code == 200
    db.expire_all()
    assert db.scalar(select(DiscoveredProfile)) is None


def test_other_users_cannot_see_or_touch_jobs(client, site):  # noqa: ARG001
    alice = auth_headers(client)
    job = start(client, alice, grant(client, alice), website_url="https://jane.example/").json()
    client.cookies.clear()
    bob = auth_headers(client, email="bob@example.com")
    for method, path in [
        ("get", f"/discovery/{job['id']}"),
        ("get", f"/profiles/{job['id']}"),
        ("post", f"/discovery/{job['id']}/cancel"),
        ("delete", f"/discovery/{job['id']}"),
    ]:
        assert getattr(client, method)(f"{API}{path}", headers=bob).status_code == 404
    assert client.get(f"{API}/discovery", headers=bob).json() == []


def test_revoking_consent_cancels_queued_jobs(client, no_worker):  # noqa: ARG001
    headers = auth_headers(client)
    consent = grant(client, headers)
    job = start(client, headers, consent).json()
    assert client.post(f"{API}/privacy/revoke", headers=headers, json={"consent_id": consent}).status_code == 200
    assert client.get(f"{API}/discovery/{job['id']}", headers=headers).json()["status"] == "cancelled"


# --------------------------------------------------------------------------- orchestrator guarantees


def _queued_job(client, headers, **body):
    return uuid.UUID(start(client, headers, grant(client, headers), **body).json()["id"])


def test_job_runs_once_and_resumes_idempotently(client, db, site, no_worker):  # noqa: ARG001
    headers = auth_headers(client)
    job_id = _queued_job(client, headers, website_url="https://jane.example/")

    Orchestrator().run(job_id, task_id="task-a")
    Orchestrator().run(job_id, task_id="task-b")  # duplicate delivery: not claimed
    assert site.calls == 1

    # Same task redelivered after a crash: re-claims, but completed steps are not repeated.
    db.execute(update(DiscoveryJob).where(DiscoveryJob.id == job_id).values(status=JobStatus.RUNNING))
    db.commit()
    Orchestrator().run(job_id, task_id="task-a")
    assert site.calls == 1
    db.expire_all()
    job = db.get(DiscoveryJob, job_id)
    assert job.status == JobStatus.COMPLETED
    assert job.progress["website"]["attempts"] == 1
    assert len(list(db.scalars(select(DiscoveredProfile).where(DiscoveredProfile.job_id == job_id)))) == 3


def test_transient_failure_retries_then_gives_up(client, db, site, no_worker):  # noqa: ARG001
    headers = auth_headers(client)
    job_id = _queued_job(client, headers, website_url="https://jane.example/")
    site.error = httpx.ConnectTimeout("slow")

    with pytest.raises(RetryLater):
        Orchestrator().run(job_id, task_id="t1")
    db.expire_all()
    job = db.get(DiscoveryJob, job_id)
    assert job.status == JobStatus.RUNNING and job.progress["website"]["status"] == "retrying"
    assert job.progress["instagram"]["status"] == "unavailable"

    Orchestrator().run(job_id, task_id="t1", final_attempt=True)
    db.expire_all()
    job = db.get(DiscoveryJob, job_id)
    assert job.status == JobStatus.FAILED and job.progress["website"]["status"] == "failed"
    assert job.progress["website"]["attempts"] == 2


def test_recovers_after_transient_failure(client, db, site, no_worker):  # noqa: ARG001
    headers = auth_headers(client)
    job_id = _queued_job(client, headers, website_url="https://jane.example/")
    site.error = httpx.ConnectError("down")
    with pytest.raises(RetryLater):
        Orchestrator().run(job_id, task_id="t1")
    site.error = None
    Orchestrator().run(job_id, task_id="t1")
    db.expire_all()
    assert db.get(DiscoveryJob, job_id).status == JobStatus.COMPLETED


def test_expired_consent_stops_job_at_checkpoint(client, db, site, no_worker):  # noqa: ARG001
    headers = auth_headers(client)
    job_id = _queued_job(client, headers, website_url="https://jane.example/")
    # Expire the consent behind the API's back (SQLite has no ledger trigger).
    db.execute(update(ConsentRecord).values(expires_at=datetime.now(UTC) - timedelta(minutes=1)))
    db.commit()
    Orchestrator().run(job_id, task_id="t1")
    db.expire_all()
    job = db.get(DiscoveryJob, job_id)
    assert job.status == JobStatus.CANCELLED and "expired" in job.error
    assert site.calls == 0


def test_adapter_crash_is_contained(client, db, site, no_worker, monkeypatch):  # noqa: ARG001
    from app.integrations.website import WebsiteAdapter

    def boom(*args, **kwargs):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(WebsiteAdapter, "lookup", boom)
    headers = auth_headers(client)
    job_id = _queued_job(client, headers, website_url="https://jane.example/")
    Orchestrator().run(job_id, task_id="t1")
    detail = client.get(f"{API}/discovery/{job_id}", headers=headers).json()
    assert detail["status"] == "failed"
    assert "secret" not in str(detail) and "unexpected error" in detail["steps"][0]["message"]


def test_sweeper_requeues_and_fails_stale(client, db, no_worker):
    headers = auth_headers(client)
    queued = _queued_job(client, headers)
    running = _queued_job(client, headers)
    old = datetime.now(UTC) - timedelta(hours=2)
    db.execute(update(DiscoveryJob).where(DiscoveryJob.id == queued).values(updated_at=old))
    db.execute(update(DiscoveryJob).where(DiscoveryJob.id == running).values(status=JobStatus.RUNNING, updated_at=old))
    db.commit()
    no_worker.clear()
    result = discovery_service.sweep(db)
    assert result == {"requeued": 1, "failed_stale": 1}
    assert no_worker == [queued]
    db.expire_all()
    assert db.get(DiscoveryJob, running).status == JobStatus.FAILED
