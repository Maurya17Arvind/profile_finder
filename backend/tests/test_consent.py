import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.errors import AppError
from app.models import ConsentRecord, DiscoveredProfile, DiscoveryJob, JobEvent, Report, User
from app.models.enums import ConsentAction, JobStatus, UserStatus
from app.services import consent_service
from app.services.storage import get_storage
from tests.helpers import PASSWORD, auth_headers, login

GRANT = {
    "subject_relationship": "self",
    "subject_name": "Alice Example",
    "scope": {"platforms": ["youtube", "linkedin"], "allow_photo_analysis": False},
    "expires_in_days": 90,
    "confirms_identity_or_authorization": True,
    "confirms_lawful_use": True,
}


def grant(client, headers, **overrides):
    return client.post("/api/v1/consent", headers=headers, json={**GRANT, **overrides})


def make_job(db, user_email: str, consent_id: uuid.UUID, status=JobStatus.QUEUED) -> DiscoveryJob:
    user = db.scalar(select(User).where(User.email == user_email))
    job = DiscoveryJob(
        user_id=user.id, consent_id=consent_id, subject_name="Alice", platforms=["youtube"], status=status
    )
    db.add(job)
    db.commit()
    return job


# ----------------------------------------------------------------------------- grant
def test_grant_consent_records_statement_scope_and_expiry(client):
    headers = auth_headers(client)
    res = grant(client, headers)
    assert res.status_code == 201
    body = res.json()
    assert body["action"] == "granted" and body["consent_type"] == "discovery"
    assert body["scope"]["platforms"] == ["linkedin", "youtube"]
    assert "Alice Example" in body["statement"] and "never used for facial recognition" in body["statement"]
    expires = datetime.fromisoformat(body["expires_at"])
    assert timedelta(days=89) < expires.replace(tzinfo=UTC) - datetime.now(UTC) <= timedelta(days=90)


def test_grant_requires_authentication(client):
    assert client.post("/api/v1/consent", json=GRANT).status_code == 401


@pytest.mark.parametrize(
    "override",
    [
        {"confirms_identity_or_authorization": False},
        {"confirms_lawful_use": False},
        {"subject_relationship": "authorized_subject"},  # missing authorization_reference
        {"scope": {"platforms": []}},
        {"scope": {"platforms": ["website"]}},
        {"scope": {"platforms": ["myspace"]}},
        {"expires_in_days": 400},
    ],
)
def test_grant_validation(client, override):
    headers = auth_headers(client)
    assert grant(client, headers, **override).status_code == 422


def test_authorized_subject_requires_reference(client):
    headers = auth_headers(client)
    res = grant(
        client,
        headers,
        subject_relationship="authorized_subject",
        subject_name="Bob Client",
        authorization_reference="Signed authorisation form dated 2026-11-30",
    )
    assert res.status_code == 201
    assert "explicitly authorised by Bob Client" in res.json()["statement"]


def test_list_consent_shows_active_and_full_history(client):
    headers = auth_headers(client)
    grant(client, headers)
    body = client.get("/api/v1/consent", headers=headers).json()
    assert len(body["active"]) == 1
    assert {r["consent_type"] for r in body["history"]} == {"terms", "privacy_policy", "discovery"}


# ----------------------------------------------------------------------------- validation (Consent Agent)
def test_validate_for_discovery_scope_expiry_and_revocation(client, db):
    headers = auth_headers(client)
    consent_id = uuid.UUID(grant(client, headers).json()["id"])
    user = db.scalar(select(User))

    assert consent_service.validate_for_discovery(db, user, consent_id, ["youtube"]).id == consent_id
    with pytest.raises(AppError) as exc:
        consent_service.validate_for_discovery(db, user, consent_id, ["youtube", "tiktok"])
    assert exc.value.code == "consent_scope_exceeded" and exc.value.details == {"platforms": ["tiktok"]}

    with pytest.raises(AppError) as exc:
        consent_service.validate_for_discovery(db, user, uuid.uuid4(), ["youtube"])
    assert exc.value.code == "consent_not_found"

    client.post("/api/v1/privacy/revoke", headers=headers, json={"consent_id": str(consent_id)})
    db.expire_all()
    with pytest.raises(AppError) as exc:
        consent_service.validate_for_discovery(db, user, consent_id, ["youtube"])
    assert exc.value.code == "consent_revoked"


def test_expired_consent_is_inactive_and_rejected(client, db):
    headers = auth_headers(client)
    user = db.scalar(select(User))
    expired = ConsentRecord(
        user_id=user.id,
        consent_type="discovery",
        action="granted",
        policy_version="v1",
        statement="old",
        scope={"platforms": ["youtube"]},
        expires_at=datetime.now(UTC) - timedelta(days=1),
    )
    db.add(expired)
    db.commit()
    assert client.get("/api/v1/consent", headers=headers).json()["active"] == []
    with pytest.raises(AppError) as exc:
        consent_service.validate_for_discovery(db, user, expired.id, ["youtube"])
    assert exc.value.code == "consent_expired"


# ----------------------------------------------------------------------------- revoke
def test_revoke_cancels_outstanding_jobs_and_appends_ledger(client, db):
    headers = auth_headers(client)
    consent_id = uuid.UUID(grant(client, headers).json()["id"])
    queued = make_job(db, "alice@example.com", consent_id, JobStatus.QUEUED)
    running = make_job(db, "alice@example.com", consent_id, JobStatus.RUNNING)
    done = make_job(db, "alice@example.com", consent_id, JobStatus.COMPLETED)

    res = client.post("/api/v1/privacy/revoke", headers=headers, json={"consent_id": str(consent_id)})
    assert res.status_code == 200
    assert set(res.json()["cancelled_job_ids"]) == {str(queued.id), str(running.id)}

    db.expire_all()
    assert db.get(DiscoveryJob, queued.id).status == JobStatus.CANCELLED
    assert db.get(DiscoveryJob, running.id).status == JobStatus.CANCELLED
    assert db.get(DiscoveryJob, done.id).status == JobStatus.COMPLETED
    assert db.scalar(select(JobEvent).where(JobEvent.job_id == queued.id)).event_type == "job.cancelled"
    # Original grant untouched; a new revoked record points at it.
    revocation = db.scalar(select(ConsentRecord).where(ConsentRecord.revokes_id == consent_id))
    assert revocation.action == ConsentAction.REVOKED
    assert client.get("/api/v1/consent", headers=headers).json()["active"] == []


def test_revoke_all_and_revoke_when_nothing_active(client):
    headers = auth_headers(client)
    grant(client, headers)
    grant(client, headers)
    res = client.post("/api/v1/privacy/revoke", headers=headers, json={})
    assert len(res.json()["revoked_consent_ids"]) == 2
    assert client.post("/api/v1/privacy/revoke", headers=headers, json={}).status_code == 404


def test_revoke_with_delete_data_removes_jobs_results_and_files(client, db):
    headers = auth_headers(client)
    consent_id = uuid.UUID(grant(client, headers).json()["id"])
    job = make_job(db, "alice@example.com", consent_id, JobStatus.COMPLETED)
    job_id = job.id
    db.add(
        DiscoveredProfile(
            job_id=job.id,
            user_id=job.user_id,
            platform="youtube",
            profile_url="https://youtube.com/@alice",
            normalized_url="youtube.com/@alice",
            source="test",
        )
    )
    key = f"reports/{job.user_id}/{job.id}.pdf"
    get_storage().put(key, b"%PDF-1.4 test", "application/pdf")
    db.add(Report(job_id=job.id, user_id=job.user_id, storage_key=key))
    db.commit()

    res = client.post(
        "/api/v1/privacy/revoke", headers=headers, json={"consent_id": str(consent_id), "delete_data": True}
    )
    assert res.status_code == 200 and res.json()["deletion_request_id"]
    db.expire_all()
    assert db.get(DiscoveryJob, job_id) is None
    assert db.query(DiscoveredProfile).count() == 0
    assert db.query(Report).count() == 0
    assert not get_storage().exists(key)


def test_user_cannot_revoke_another_users_consent(client):
    alice = auth_headers(client)
    consent_id = grant(client, alice).json()["id"]
    bob = auth_headers(client, email="bob@example.com")
    res = client.post("/api/v1/privacy/revoke", headers=bob, json={"consent_id": consent_id})
    assert res.status_code == 404
    assert len(client.get("/api/v1/consent", headers=alice).json()["active"]) == 1
    # Bob's listing never includes Alice's records.
    assert all(
        r["subject_name"] != "Alice Example" for r in client.get("/api/v1/consent", headers=bob).json()["history"]
    )


# ----------------------------------------------------------------------------- deletion requests
def test_account_deletion_requires_password_and_anonymises(client, db):
    headers = auth_headers(client)
    grant(client, headers)
    bad = client.post("/api/v1/privacy/deletion-requests", headers=headers, json={"scope": "account", "password": "x"})
    assert bad.status_code == 400

    res = client.post(
        "/api/v1/privacy/deletion-requests", headers=headers, json={"scope": "account", "password": PASSWORD}
    )
    assert res.status_code == 201 and res.json()["status"] == "completed"
    db.expire_all()
    user = db.scalar(select(User))
    assert user.status == UserStatus.DELETED and user.email.endswith("@deleted.invalid")
    assert all(r.subject_name is None for r in db.scalars(select(ConsentRecord)))
    assert login(client).status_code == 401
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_all_personal_data_deletion_keeps_account(client, db):
    headers = auth_headers(client)
    consent_id = uuid.UUID(grant(client, headers).json()["id"])
    make_job(db, "alice@example.com", consent_id, JobStatus.COMPLETED)
    res = client.post("/api/v1/privacy/deletion-requests", headers=headers, json={"scope": "all_personal_data"})
    assert res.status_code == 201 and res.json()["details"]["jobs_deleted"] == 1
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    listing = client.get("/api/v1/privacy/deletion-requests", headers=headers).json()
    assert listing[0]["scope"] == "all_personal_data"


# ----------------------------------------------------------------------------- preview
def test_preview_returns_exact_statement_without_storing(client, db):
    headers = auth_headers(client)
    draft = {k: v for k, v in GRANT.items() if not k.startswith("confirms_")}
    res = client.post("/api/v1/consent/preview", headers=headers, json=draft)
    assert res.status_code == 200, res.text
    preview = res.json()
    assert "youtube" in preview["statement"] and "never used for facial recognition" in preview["statement"]
    assert db.scalar(select(ConsentRecord).where(ConsentRecord.consent_type == "discovery")) is None

    granted = grant(client, headers).json()
    assert granted["statement"] == preview["statement"]


def test_preview_validates_authorised_subject_and_requires_auth(client):
    draft = {k: v for k, v in GRANT.items() if not k.startswith("confirms_")}
    assert client.post("/api/v1/consent/preview", json=draft).status_code == 401
    headers = auth_headers(client)
    bad = {**draft, "subject_relationship": "authorized_subject", "subject_name": "Bob"}
    assert client.post("/api/v1/consent/preview", headers=headers, json=bad).status_code == 422
    ok = {**bad, "authorization_reference": "Signed letter, 1 Dec 2026"}
    res = client.post("/api/v1/consent/preview", headers=headers, json=ok)
    assert res.status_code == 200 and "Signed letter, 1 Dec 2026" in res.json()["statement"]
