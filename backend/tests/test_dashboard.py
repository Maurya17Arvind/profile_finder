import uuid

from sqlalchemy import select

from app.models import DiscoveredProfile, Report, Subscription, User
from app.models.enums import ConfirmationStatus, JobStatus, ReportStatus, SubscriptionPlan
from tests.helpers import auth_headers
from tests.test_consent import grant, make_job

URL = "/api/v1/account/overview"


def test_overview_requires_authentication(client):
    assert client.get(URL).status_code == 401


def test_overview_for_new_user_is_empty_and_on_free_plan(client):
    headers = auth_headers(client)
    res = client.get(URL, headers=headers)
    assert res.status_code == 200, res.text
    body = res.json()

    assert body["user"]["email"] == "alice@example.com"
    plan = body["plan"]
    assert plan["plan_id"] == "free" and plan["plan_name"] == "Free"
    assert plan["jobs_used"] == 0 and plan["jobs_limit"] == 3
    assert plan["connected_accounts_limit"] == 2
    assert plan["period_start"] < plan["resets_at"]

    assert body["stats"] == {
        "discovery_jobs": 0,
        "profiles_found": 0,
        "profiles_confirmed": 0,
        "profiles_pending_review": 0,
        "active_consents": 0,
        "connected_accounts": 0,
        "reports_ready": 0,
    }
    assert body["security"]["email_verified"] is True
    assert body["security"]["mfa_enabled"] is False
    assert body["security"]["active_sessions"] == 1
    assert body["recent_jobs"] == []

    actions = [a["action"] for a in body["recent_activity"]]
    assert actions[0] == "auth.login"
    assert {"auth.register", "auth.email_verified"} <= set(actions)


def test_overview_counts_jobs_profiles_consents_and_reports(client, db):
    headers = auth_headers(client)
    consent_id = uuid.UUID(grant(client, headers).json()["id"])
    job = make_job(db, "alice@example.com", consent_id, JobStatus.COMPLETED)
    make_job(db, "alice@example.com", consent_id, JobStatus.QUEUED)
    for i, status in enumerate([ConfirmationStatus.CONFIRMED, ConfirmationStatus.PENDING, ConfirmationStatus.PENDING]):
        db.add(
            DiscoveredProfile(
                job_id=job.id,
                user_id=job.user_id,
                platform="youtube",
                profile_url=f"https://youtube.com/@alice{i}",
                normalized_url=f"youtube.com/@alice{i}",
                source="test",
                confirmation_status=status,
            )
        )
    db.add(Report(job_id=job.id, user_id=job.user_id, status=ReportStatus.READY))
    db.commit()

    body = client.get(URL, headers=headers).json()
    stats = body["stats"]
    assert stats["discovery_jobs"] == 2
    assert stats["profiles_found"] == 3
    assert stats["profiles_confirmed"] == 1
    assert stats["profiles_pending_review"] == 2
    assert stats["active_consents"] == 1
    assert stats["reports_ready"] == 1
    assert body["plan"]["jobs_used"] == 2

    jobs = body["recent_jobs"]
    assert len(jobs) == 2
    completed = next(j for j in jobs if j["id"] == str(job.id))
    assert completed["profiles_found"] == 3 and completed["status"] == "completed"
    assert body["recent_activity"][0]["action"] == "consent.granted"


def test_overview_reflects_paid_plan_limits(client, db):
    headers = auth_headers(client)
    user = db.scalar(select(User).where(User.email == "alice@example.com"))
    sub = db.scalar(select(Subscription).where(Subscription.user_id == user.id))
    sub.plan = SubscriptionPlan.PRO
    db.commit()

    plan = client.get(URL, headers=headers).json()["plan"]
    assert plan["plan_id"] == "pro" and plan["jobs_limit"] == 30


def test_overview_never_includes_other_users_data(client, db):
    alice = auth_headers(client)
    consent_id = uuid.UUID(grant(client, alice).json()["id"])
    make_job(db, "alice@example.com", consent_id)

    bob = auth_headers(client, email="bob@example.com")
    body = client.get(URL, headers=bob).json()
    assert body["user"]["email"] == "bob@example.com"
    assert body["stats"]["discovery_jobs"] == 0 and body["stats"]["active_consents"] == 0
    assert body["recent_jobs"] == []
    assert all(a["action"] != "consent.granted" for a in body["recent_activity"])
