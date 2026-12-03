from datetime import timedelta

import pytest

from app.models import ConsentRecord, User
from app.models.enums import ConsentAction, ConsentType
from app.security.encryption import DecryptionError, decrypt, encrypt
from app.security.passwords import hash_password, verify_password
from app.security.tokens import (
    TokenError,
    create_access_token,
    create_purpose_token,
    decode_access_token,
    decode_purpose_token,
)


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["database"] is True


def test_security_headers(client):
    res = client.get("/api/health")
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"


def test_password_hashing_roundtrip():
    h = hash_password("S3cure-password!")
    assert h.startswith("$argon2id$")
    assert "S3cure-password!" not in h
    assert verify_password("S3cure-password!", h)
    assert not verify_password("wrong", h)
    assert not verify_password("anything", None)


def test_access_token_roundtrip():
    import uuid

    uid = uuid.uuid4()
    payload = decode_access_token(create_access_token(uid, "user", 3))
    assert payload["sub"] == str(uid) and payload["ver"] == 3


def test_purpose_token_rejects_wrong_purpose_and_expiry():
    import uuid

    token = create_purpose_token(uuid.uuid4(), "verify_email", timedelta(minutes=5))
    with pytest.raises(TokenError):
        decode_purpose_token(token, "reset_password")
    with pytest.raises(TokenError):
        decode_access_token(token)
    expired = create_purpose_token(uuid.uuid4(), "verify_email", timedelta(seconds=-1))
    with pytest.raises(TokenError, match="expired"):
        decode_purpose_token(expired, "verify_email")


def test_encryption_roundtrip_and_tamper_detection():
    ct = encrypt("oauth-access-token")
    assert "oauth-access-token" not in ct
    assert decrypt(ct) == "oauth-access-token"
    with pytest.raises(DecryptionError):
        decrypt(ct[:-4] + "AAAA")


def test_models_persist_with_uuid_and_json(db):
    user = User(email="a@example.com", full_name="A", password_hash=hash_password("x" * 12))
    db.add(user)
    db.flush()
    rec = ConsentRecord(
        user_id=user.id,
        consent_type=ConsentType.DISCOVERY,
        action=ConsentAction.GRANTED,
        policy_version="v1",
        statement="I consent",
        scope={"platforms": ["youtube"]},
    )
    db.add(rec)
    db.commit()
    loaded = db.get(ConsentRecord, rec.id)
    assert loaded.scope == {"platforms": ["youtube"]}
    assert loaded.user_id == user.id


def test_public_plans_catalogue(client):
    res = client.get("/api/v1/public/plans")
    assert res.status_code == 200
    plans = {p["id"]: p for p in res.json()}
    assert set(plans) == {"free", "pro", "business"}
    assert set(plans["pro"]["prices"]) == {"INR", "USD"}
    assert "provider_price_env" not in plans["pro"]


def test_cors_origins_accepts_comma_separated_and_json(monkeypatch):
    from app.core.config import Settings

    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:4300, https://app.example.com")
    assert Settings().cors_origins == ["http://localhost:4300", "https://app.example.com"]
    monkeypatch.setenv("CORS_ORIGINS", '["https://a.example.com"]')
    assert Settings().cors_origins == ["https://a.example.com"]
