"""Transactional e-mail.

Backends: ``smtp`` (real delivery; Mailpit locally), ``console`` (logs the message) and
``memory`` (stores messages in ``outbox`` — used by tests).
"""

import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from html import escape

from app.core.config import get_settings

logger = logging.getLogger("profilefinder.email")


@dataclass
class SentEmail:
    to: str
    subject: str
    text: str
    html: str


outbox: list[SentEmail] = []


def send_email(to: str, subject: str, text: str, html: str | None = None) -> None:
    settings = get_settings()
    html = html or f"<pre>{escape(text)}</pre>"
    if settings.email_backend == "memory":
        outbox.append(SentEmail(to, subject, text, html))
        return
    if settings.email_backend == "console":
        logger.warning("E-mail to %s | %s\n%s", to, subject, text)
        return

    msg = EmailMessage()
    msg["From"] = settings.email_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        if settings.smtp_use_tls:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(msg)


def _layout(title: str, body_html: str, action_url: str | None = None, action_label: str | None = None) -> str:
    button = (
        f'<p><a href="{escape(action_url)}" style="background:#4d6a79;color:#fff;padding:12px 20px;'
        f'border-radius:8px;text-decoration:none;display:inline-block">{escape(action_label or "")}</a></p>'
        if action_url
        else ""
    )
    return (
        '<div style="font-family:Inter,Arial,sans-serif;max-width:560px;margin:auto;color:#1f2d34">'
        f'<img src="{escape(get_settings().frontend_url)}/brand/icon-192.png" width="40" height="40" '
        'alt="ProfileFinder AI" style="border-radius:10px;display:block;margin-bottom:16px">'
        f'<h2 style="color:#3f5764">{escape(title)}</h2>{body_html}{button}'
        '<p style="color:#6b7b84;font-size:12px">ProfileFinder AI — consent-based profile discovery.</p></div>'
    )


def send_verification_email(to: str, name: str, token: str) -> None:
    url = f"{get_settings().frontend_url}/auth/verify-email?token={token}"
    text = (
        f"Hi {name},\n\nConfirm your e-mail address to activate your account:\n{url}\n\nThe link expires in 24 hours."
    )
    html = _layout(
        "Verify your e-mail",
        f"<p>Hi {escape(name)},</p><p>Confirm your e-mail address to activate your account.</p>",
        url,
        "Verify e-mail",
    )
    send_email(to, "Verify your ProfileFinder AI account", text, html)


def send_existing_account_email(to: str) -> None:
    url = f"{get_settings().frontend_url}/auth/login"
    text = f"Someone tried to register with this e-mail address, but an account already exists.\nSign in: {url}\nIf this wasn't you, you can ignore this message."
    send_email(
        to,
        "You already have a ProfileFinder AI account",
        text,
        _layout("Account already exists", f"<p>{escape(text)}</p>", url, "Sign in"),
    )


def send_password_reset_email(to: str, name: str, token: str) -> None:
    url = f"{get_settings().frontend_url}/auth/reset-password?token={token}"
    text = f"Hi {name},\n\nReset your password using this link (valid for 30 minutes):\n{url}\n\nIf you didn't request this, ignore this e-mail."
    html = _layout(
        "Reset your password",
        f"<p>Hi {escape(name)},</p><p>Use the button below to choose a new password. The link is valid for 30 minutes.</p>",
        url,
        "Reset password",
    )
    send_email(to, "Reset your ProfileFinder AI password", text, html)


def mask_email(email: str) -> str:
    """a***@example.com: enough to recognise, not enough to harvest."""
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"


def send_email_change_verification(to: str, name: str, token: str) -> None:
    url = f"{get_settings().frontend_url}/auth/confirm-email-change?token={token}"
    text = (
        f"Hi {name},\n\nConfirm this as the new e-mail address for your ProfileFinder AI account:\n{url}\n\n"
        "The link expires in 1 hour. Your address will not change until you open it.\n"
        "If you didn't request this, ignore this e-mail."
    )
    html = _layout(
        "Confirm your new e-mail",
        f"<p>Hi {escape(name)},</p><p>Confirm this as the new e-mail address for your ProfileFinder AI account. "
        "The link expires in 1 hour. Your address will not change until you open it.</p>",
        url,
        "Confirm new e-mail",
    )
    send_email(to, "Confirm your new ProfileFinder AI e-mail address", text, html)


def send_email_change_requested_notice(to: str, name: str, new_masked: str) -> None:
    text = (
        f"Hi {name},\n\nSomeone (hopefully you) asked to change your ProfileFinder AI e-mail address to {new_masked}.\n"
        "Nothing changes unless the link sent to the new address is opened.\n"
        "If this wasn't you, change your password now. Doing so also cancels the request."
    )
    html = _layout(
        "E-mail change requested",
        f"<p>Hi {escape(name)},</p><p>Someone (hopefully you) asked to change your ProfileFinder AI e-mail address "
        f"to <strong>{escape(new_masked)}</strong>. Nothing changes unless the link sent to the new address is opened.</p>"
        "<p>If this wasn't you, change your password now. Doing so also cancels the request.</p>",
        f"{get_settings().frontend_url}/app/settings/security",
        "Review security",
    )
    send_email(to, "Your ProfileFinder AI e-mail change request", text, html)


def send_email_changed_notice(to: str, name: str, new_masked: str) -> None:
    text = (
        f"Hi {name},\n\nThe e-mail address on your ProfileFinder AI account was changed to {new_masked}, "
        "and every device was signed out.\nIf this wasn't you, reply to this e-mail immediately so we can help."
    )
    html = _layout(
        "Your e-mail address was changed",
        f"<p>Hi {escape(name)},</p><p>The e-mail address on your ProfileFinder AI account was changed to "
        f"<strong>{escape(new_masked)}</strong>, and every device was signed out.</p>"
        "<p>If this wasn't you, reply to this e-mail immediately so we can help.</p>",
    )
    send_email(to, "Your ProfileFinder AI e-mail address was changed", text, html)


def send_email_in_use_notice(to: str) -> None:
    url = f"{get_settings().frontend_url}/auth/login"
    text = (
        "Someone tried to change their ProfileFinder AI account to use this e-mail address, but it already "
        f"belongs to an account. Nothing was changed.\nSign in: {url}\nIf this wasn't you, you can ignore this message."
    )
    send_email(
        to,
        "This e-mail address is already registered",
        text,
        _layout("Address already registered", f"<p>{escape(text)}</p>", url, "Sign in"),
    )
