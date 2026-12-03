import re
from datetime import timedelta

from sqlalchemy import select

from app.models import AuditLog, User
from app.security.tokens import create_purpose_token
from app.services import email as mailer
from tests.helpers import PASSWORD, XHR, auth_headers, login

API = "/api/v1/auth"


def request_change(client, headers, new_email="alice.new@example.com", password=PASSWORD):
    return client.post(f"{API}/email-change", headers=headers, json={"new_email": new_email, "password": password})


def change_token() -> str:
    for msg in reversed(mailer.outbox):
        m = re.search(r"/auth/confirm-email-change\?token=([\w\-\.]+)", msg.text)
        if m:
            return m.group(1)
    raise AssertionError("no e-mail change link sent")


def confirm(client, token):
    return client.post(f"{API}/email-change/confirm", json={"token": token})


def test_full_email_change_flow(client, db):
    headers = auth_headers(client)
    mailer.outbox.clear()

    res = request_change(client, headers, "  Alice.New@Example.com ")
    assert res.status_code == 202, res.text
    # Link goes to the NEW address; the old address only gets a masked notice.
    assert [m.to for m in mailer.outbox] == ["alice.new@example.com", "alice@example.com"]
    notice = mailer.outbox[1].text
    assert "a***@example.com" in notice and "alice.new@example.com" not in notice
    # Nothing changes until the link is opened.
    assert client.get(f"{API}/me", headers=headers).json()["email"] == "alice@example.com"

    res = confirm(client, change_token())
    assert res.status_code == 200, res.text
    assert "alice.new@example.com" in res.json()["message"]

    db.expire_all()
    user = db.scalar(select(User))
    assert user.email == "alice.new@example.com" and user.is_email_verified
    # Every session ended: old access token, refresh cookie and old e-mail sign-in all fail.
    assert client.get(f"{API}/me", headers=headers).status_code == 401
    assert client.post(f"{API}/refresh", headers=XHR).status_code == 401
    assert login(client).status_code == 401
    assert login(client, email="alice.new@example.com").status_code == 200
    # The old address is told the change happened.
    assert mailer.outbox[-1].to == "alice@example.com" and "was changed" in mailer.outbox[-1].subject
    actions = {a.action for a in db.scalars(select(AuditLog))}
    assert {"account.email_change_requested", "account.email_changed"} <= actions


def test_link_is_single_use(client):
    headers = auth_headers(client)
    request_change(client, headers)
    token = change_token()
    assert confirm(client, token).status_code == 200
    assert confirm(client, token).status_code == 400


def test_password_change_cancels_pending_link(client):
    headers = auth_headers(client)
    request_change(client, headers)
    token = change_token()
    new_pw = "Another-password-99"
    res = client.post(
        f"{API}/change-password", headers=headers, json={"current_password": PASSWORD, "new_password": new_pw}
    )
    assert res.status_code == 200
    assert confirm(client, token).status_code == 400


def test_request_requires_password_and_a_different_address(client):
    headers = auth_headers(client)
    assert request_change(client, headers, password="wrong-password-1").json()["error"]["code"] == "invalid_password"
    assert request_change(client, headers, "ALICE@example.com").json()["error"]["code"] == "same_email"
    assert request_change(client, headers, "not-an-email").status_code == 422
    assert (
        client.post(f"{API}/email-change", json={"new_email": "x@example.com", "password": PASSWORD}).status_code == 401
    )


def test_taken_address_is_not_revealed(client):
    auth_headers(client, email="bob@example.com")
    client.cookies.clear()
    headers = auth_headers(client)
    mailer.outbox.clear()

    taken = request_change(client, headers, "bob@example.com")
    free = request_change(client, headers, "carol@example.com")
    assert taken.status_code == free.status_code == 202
    assert taken.json()["message"].replace("bob@", "X@") == free.json()["message"].replace("carol@", "X@")
    # Bob gets a notice, never a link; Alice's old address is not notified about the taken attempt.
    bob_mail = [m for m in mailer.outbox if m.to == "bob@example.com"]
    assert len(bob_mail) == 1 and "confirm-email-change" not in bob_mail[0].text


def test_address_taken_after_request_is_rejected(client):
    headers = auth_headers(client)
    request_change(client, headers, "dave@example.com")
    token = change_token()
    client.cookies.clear()
    auth_headers(client, email="dave@example.com")  # someone registers it meanwhile
    res = confirm(client, token)
    assert res.status_code == 409 and res.json()["error"]["code"] == "email_taken"


def test_forged_or_wrong_purpose_tokens_rejected(client, db):
    auth_headers(client)
    user = db.scalar(select(User))
    wrong_purpose = create_purpose_token(user.id, "verify_email", timedelta(hours=1), new_email="evil@example.com")
    assert confirm(client, wrong_purpose).status_code == 400
    no_fp = create_purpose_token(user.id, "change_email", timedelta(hours=1), new_email="evil@example.com")
    assert confirm(client, no_fp).status_code == 400
    assert confirm(client, "x" * 40).status_code == 400
