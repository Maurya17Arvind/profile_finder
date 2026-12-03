from datetime import timedelta

import pyotp
from sqlalchemy import select

from app.core.config import get_settings
from app.models import AuditLog, ConsentRecord, Subscription, User
from app.security.tokens import create_purpose_token
from app.services import email as mailer
from tests.helpers import PASSWORD, XHR, auth_headers, last_token, login, register, register_and_verify

API = "/api/v1/auth"


def set_refresh(client, value):
    client.cookies.clear()
    client.cookies.set("pf_refresh", value)


# --------------------------------------------------------------------- registration
def test_register_creates_unverified_user_with_terms_consent_and_free_plan(client, db):
    res = register(client, email="Alice@Example.com")
    assert res.status_code == 201
    user = db.scalar(select(User))
    assert user.email == "alice@example.com"  # normalised
    assert not user.is_email_verified
    assert user.password_hash != PASSWORD and user.password_hash.startswith("$argon2id$")
    types = {c.consent_type for c in db.scalars(select(ConsentRecord))}
    assert types == {"terms", "privacy_policy"}
    assert db.scalar(select(Subscription)).plan == "free"
    assert mailer.outbox[-1].to == "alice@example.com"


def test_register_validation_errors(client):
    res = client.post(
        f"{API}/register",
        json={"full_name": "A", "email": "bad", "password": "short", "confirm_password": "x", "accept_terms": False},
    )
    assert res.status_code == 422
    fields = {d["field"] for d in res.json()["error"]["details"]}
    assert {"full_name", "email", "password", "accept_terms"} <= fields


def test_register_password_mismatch(client):
    res = client.post(
        f"{API}/register",
        json={
            "full_name": "Al Ice",
            "email": "a@example.com",
            "password": PASSWORD,
            "confirm_password": PASSWORD + "x",
            "accept_terms": True,
        },
    )
    assert res.status_code == 422


def test_register_duplicate_email_does_not_leak_existence(client, db):
    register(client)
    res = register(client)
    assert res.status_code == 201  # identical response
    assert db.query(User).count() == 1
    assert "already" in mailer.outbox[-1].subject


# --------------------------------------------------------------------- email verification
def test_login_blocked_until_email_verified(client):
    register(client)
    res = login(client)
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "email_not_verified"
    assert client.post(f"{API}/verify-email", json={"token": last_token("verify-email")}).status_code == 200
    assert login(client).status_code == 200


def test_verify_email_rejects_garbage_and_wrong_purpose_token(client, db):
    register(client)
    assert client.post(f"{API}/verify-email", json={"token": "not-a-real-token"}).status_code == 400
    user = db.scalar(select(User))
    wrong = create_purpose_token(user.id, "reset_password", timedelta(minutes=5))
    assert client.post(f"{API}/verify-email", json={"token": wrong}).status_code == 400


def test_resend_verification(client):
    register(client)
    n = len(mailer.outbox)
    assert client.post(f"{API}/resend-verification", json={"email": "alice@example.com"}).status_code == 202
    assert len(mailer.outbox) == n + 1
    # Unknown e-mail: same response, nothing sent.
    assert client.post(f"{API}/resend-verification", json={"email": "nobody@example.com"}).status_code == 202
    assert len(mailer.outbox) == n + 1


# --------------------------------------------------------------------- login / tokens
def test_login_success_returns_access_token_and_httponly_refresh_cookie(client):
    register_and_verify(client)
    res = login(client)
    assert res.status_code == 200
    body = res.json()
    assert body["access_token"] and body["user"]["email"] == "alice@example.com"
    assert "password_hash" not in body["user"]
    cookie = res.headers["set-cookie"]
    assert "pf_refresh=" in cookie and "HttpOnly" in cookie and "SameSite=strict" in cookie
    assert "Path=/api/v1/auth" in cookie


def test_login_wrong_password_and_unknown_user_are_indistinguishable(client):
    register_and_verify(client)
    a = login(client, password="Wrong-password-1")
    b = login(client, email="ghost@example.com")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_account_lockout_after_repeated_failures(client, db):
    register_and_verify(client)
    for _ in range(get_settings().max_failed_logins):
        assert login(client, password="Wrong-password-1").status_code == 401
    res = login(client)  # even the right password is refused while locked
    assert res.status_code == 403 and res.json()["error"]["code"] == "account_locked"
    assert db.scalar(select(AuditLog).where(AuditLog.action == "auth.account_locked")) is not None


def test_me_requires_valid_token(client):
    assert client.get(f"{API}/me").status_code == 401
    assert client.get(f"{API}/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    headers = auth_headers(client)
    res = client.get(f"{API}/me", headers=headers)
    assert res.status_code == 200 and res.json()["full_name"] == "Alice Example"


def test_refresh_rotates_token_and_detects_reuse(client):
    register_and_verify(client)
    login(client)
    old_cookie = client.cookies.get("pf_refresh")

    res = client.post(f"{API}/refresh", headers=XHR)
    assert res.status_code == 200 and res.json()["access_token"]
    new_cookie = client.cookies.get("pf_refresh")
    assert new_cookie != old_cookie

    # Replaying the rotated token revokes the whole family, including the new one.
    set_refresh(client, old_cookie)
    assert client.post(f"{API}/refresh", headers=XHR).status_code == 401
    set_refresh(client, new_cookie)
    assert client.post(f"{API}/refresh", headers=XHR).status_code == 401


def test_refresh_requires_csrf_header(client):
    register_and_verify(client)
    login(client)
    res = client.post(f"{API}/refresh")
    assert res.status_code == 403 and res.json()["error"]["code"] == "csrf_check_failed"


def test_logout_revokes_refresh_token(client):
    register_and_verify(client)
    login(client)
    cookie = client.cookies.get("pf_refresh")
    assert client.post(f"{API}/logout", headers=XHR).status_code == 200
    set_refresh(client, cookie)
    assert client.post(f"{API}/refresh", headers=XHR).status_code == 401


def test_logout_all_invalidates_access_tokens(client):
    headers = auth_headers(client)
    assert client.post(f"{API}/logout-all", headers=headers).status_code == 200
    assert client.get(f"{API}/me", headers=headers).status_code == 401


# --------------------------------------------------------------------- password reset
def test_forgot_and_reset_password_flow_is_single_use(client):
    register_and_verify(client)
    old_headers = {"Authorization": f"Bearer {login(client).json()['access_token']}"}
    assert client.post(f"{API}/forgot-password", json={"email": "alice@example.com"}).status_code == 202
    token = last_token("reset-password")
    new_pw = "Brand-new-password-7"
    body = {"token": token, "password": new_pw, "confirm_password": new_pw}
    assert client.post(f"{API}/reset-password", json=body).status_code == 200
    assert client.post(f"{API}/reset-password", json=body).status_code == 400  # single use
    assert login(client).status_code == 401
    assert login(client, password=new_pw).status_code == 200
    assert client.get(f"{API}/me", headers=old_headers).status_code == 401  # old tokens revoked


def test_forgot_password_unknown_email_is_silent(client):
    res = client.post(f"{API}/forgot-password", json={"email": "ghost@example.com"})
    assert res.status_code == 202
    assert mailer.outbox == []


def test_change_password(client):
    headers = auth_headers(client)
    bad = client.post(
        f"{API}/change-password", headers=headers, json={"current_password": "nope", "new_password": "Another-pass-99"}
    )
    assert bad.status_code == 400
    ok = client.post(
        f"{API}/change-password",
        headers=headers,
        json={"current_password": PASSWORD, "new_password": "Another-pass-99"},
    )
    assert ok.status_code == 200
    assert login(client, password="Another-pass-99").status_code == 200


# --------------------------------------------------------------------- MFA
def test_mfa_enable_login_and_disable(client):
    headers = auth_headers(client)
    setup = client.post(f"{API}/mfa/setup", headers=headers).json()
    totp = pyotp.TOTP(setup["secret"])
    assert client.post(f"{API}/mfa/enable", headers=headers, json={"code": "000000"}).status_code == 400
    assert client.post(f"{API}/mfa/enable", headers=headers, json={"code": totp.now()}).status_code == 200

    first = login(client).json()
    assert first["mfa_required"] is True and first["access_token"] is None
    bad = client.post(f"{API}/login/mfa", json={"mfa_token": first["mfa_token"], "code": "000000"})
    assert bad.status_code == 401
    good = client.post(f"{API}/login/mfa", json={"mfa_token": first["mfa_token"], "code": totp.now()})
    assert good.status_code == 200 and good.json()["access_token"]

    headers = {"Authorization": f"Bearer {good.json()['access_token']}"}
    res = client.post(f"{API}/mfa/disable", headers=headers, json={"password": PASSWORD, "code": totp.now()})
    assert res.status_code == 200
    assert login(client).json()["mfa_required"] is False


def test_mfa_secret_is_stored_encrypted(client, db):
    headers = auth_headers(client)
    secret = client.post(f"{API}/mfa/setup", headers=headers).json()["secret"]
    db.expire_all()
    user = db.scalar(select(User))
    assert user.mfa_secret_encrypted and secret not in user.mfa_secret_encrypted


# --------------------------------------------------------------------- sessions & rate limit
def test_sessions_listing_marks_current(client):
    headers = auth_headers(client)
    sessions = client.get(f"{API}/sessions", headers=headers).json()
    assert len(sessions) == 1 and sessions[0]["current"] is True


def test_login_rate_limit(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "auth_rate_limit_per_minute", 3)
    codes = [login(client, email="x@example.com").status_code for _ in range(5)]
    assert codes[:3] == [401, 401, 401]
    assert codes[3] == 429
