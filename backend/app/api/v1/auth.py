import uuid

import segno
from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import ClientInfo, client_info, get_current_user, require_xhr
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import enforce
from app.models import User
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    EmailChangeRequest,
    EmailRequest,
    LoginRequest,
    MessageResponse,
    MfaCodeRequest,
    MfaDisableRequest,
    MfaLoginRequest,
    MfaSetupResponse,
    RegisterRequest,
    ResetPasswordRequest,
    SessionOut,
    TokenRequest,
    UpdateProfileRequest,
    UserOut,
)
from app.security.tokens import hash_token
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_PATH = "/api/v1/auth"


def _limit(name: str, info: ClientInfo, extra: str = "") -> None:
    enforce(f"{name}:{info.ip}:{extra}", get_settings().auth_rate_limit_per_minute)


def _set_refresh_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        s.refresh_cookie_name,
        token,
        max_age=s.refresh_token_ttl_days * 86400,
        httponly=True,
        secure=s.cookie_secure,
        samesite="strict",
        path=REFRESH_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(
        s.refresh_cookie_name, path=REFRESH_COOKIE_PATH, httponly=True, secure=s.cookie_secure, samesite="strict"
    )


def _session_response(response: Response, issued: auth_service.IssuedSession) -> AuthResponse:
    _set_refresh_cookie(response, issued.refresh_token)
    response.headers["Cache-Control"] = "no-store"
    return AuthResponse(
        access_token=issued.access_token, expires_in=issued.expires_in, user=UserOut.model_validate(issued.user)
    )


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=MessageResponse)
def register(body: RegisterRequest, db: Session = Depends(get_db), info: ClientInfo = Depends(client_info)):
    _limit("register", info)
    auth_service.register(
        db, full_name=body.full_name, email=body.email, password=body.password, ip=info.ip, ua=info.user_agent
    )
    return MessageResponse(message="Account created. Check your inbox to verify your e-mail address.")


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(body: TokenRequest, db: Session = Depends(get_db), info: ClientInfo = Depends(client_info)):
    _limit("verify", info)
    auth_service.verify_email(db, body.token, info.ip)
    return MessageResponse(message="Your e-mail address has been verified. You can now sign in.")


@router.post("/resend-verification", status_code=status.HTTP_202_ACCEPTED, response_model=MessageResponse)
def resend_verification(body: EmailRequest, db: Session = Depends(get_db), info: ClientInfo = Depends(client_info)):
    _limit("resend", info, body.email.lower())
    auth_service.resend_verification(db, body.email)
    return MessageResponse(message="If the account exists and is unverified, a new link has been sent.")


@router.post("/login", response_model=AuthResponse)
def login(
    body: LoginRequest, response: Response, db: Session = Depends(get_db), info: ClientInfo = Depends(client_info)
):
    _limit("login", info, body.email.lower())
    user = auth_service.authenticate(db, email=body.email, password=body.password, ip=info.ip, ua=info.user_agent)
    if user.mfa_enabled:
        return AuthResponse(mfa_required=True, mfa_token=auth_service.create_mfa_challenge(user))
    return _session_response(response, auth_service.issue_session(db, user, info.ip, info.user_agent))


@router.post("/login/mfa", response_model=AuthResponse)
def login_mfa(
    body: MfaLoginRequest, response: Response, db: Session = Depends(get_db), info: ClientInfo = Depends(client_info)
):
    _limit("login-mfa", info)
    user = auth_service.complete_mfa_login(db, body.mfa_token, body.code, info.ip, info.user_agent)
    return _session_response(response, auth_service.issue_session(db, user, info.ip, info.user_agent))


@router.post("/refresh", response_model=AuthResponse, dependencies=[Depends(require_xhr)])
def refresh(
    request: Request, response: Response, db: Session = Depends(get_db), info: ClientInfo = Depends(client_info)
):
    raw = request.cookies.get(get_settings().refresh_cookie_name)
    issued = auth_service.refresh_session(db, raw, info.ip, info.user_agent)
    return _session_response(response, issued)


@router.post("/logout", response_model=MessageResponse, dependencies=[Depends(require_xhr)])
def logout(
    request: Request, response: Response, db: Session = Depends(get_db), info: ClientInfo = Depends(client_info)
):
    auth_service.logout(db, request.cookies.get(get_settings().refresh_cookie_name), info.ip)
    _clear_refresh_cookie(response)
    return MessageResponse(message="Signed out")


@router.post("/logout-all", response_model=MessageResponse)
def logout_all(
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    auth_service.logout_everywhere(db, user, info.ip)
    _clear_refresh_cookie(response)
    return MessageResponse(message="Signed out of all devices")


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED, response_model=MessageResponse)
def forgot_password(body: EmailRequest, db: Session = Depends(get_db), info: ClientInfo = Depends(client_info)):
    _limit("forgot", info, body.email.lower())
    auth_service.forgot_password(db, body.email, info.ip)
    return MessageResponse(message="If an account exists for that e-mail, a reset link has been sent.")


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db), info: ClientInfo = Depends(client_info)):
    _limit("reset", info)
    auth_service.reset_password(db, body.token, body.password, info.ip)
    return MessageResponse(message="Your password has been reset. Please sign in.")


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(
    body: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    return auth_service.update_profile(db, user, body.full_name, info.ip)


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    body: ChangePasswordRequest,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    auth_service.change_password(db, user, body.current_password, body.new_password, info.ip)
    _clear_refresh_cookie(response)
    return MessageResponse(message="Password changed. Please sign in again.")


@router.post("/email-change", status_code=status.HTTP_202_ACCEPTED, response_model=MessageResponse)
def request_email_change(
    body: EmailChangeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    _limit("email-change", info, str(user.id))
    auth_service.request_email_change(db, user, body.new_email, body.password, info.ip)
    return MessageResponse(
        message=f"If {body.new_email} can be used, a confirmation link has been sent to it. "
        "Your address will not change until you open that link."
    )


@router.post("/email-change/confirm", response_model=MessageResponse)
def confirm_email_change(
    body: TokenRequest, response: Response, db: Session = Depends(get_db), info: ClientInfo = Depends(client_info)
):
    _limit("email-change-confirm", info)
    user = auth_service.confirm_email_change(db, body.token, info.ip)
    _clear_refresh_cookie(response)
    return MessageResponse(message=f"Your e-mail address is now {user.email}. Please sign in again.")


@router.get("/sessions", response_model=list[SessionOut])
def sessions(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    raw = request.cookies.get(get_settings().refresh_cookie_name)
    current_hash = hash_token(raw) if raw else None
    return [
        SessionOut.model_validate(s).model_copy(update={"current": s.refresh_token_hash == current_hash})
        for s in auth_service.list_sessions(db, user)
    ]


@router.delete("/sessions/{session_id}", response_model=MessageResponse)
def revoke_session(
    session_id: uuid.UUID,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    session = auth_service.revoke_session(db, user, session_id, info.ip)
    raw = request.cookies.get(get_settings().refresh_cookie_name)
    if raw and session.refresh_token_hash == hash_token(raw):
        _clear_refresh_cookie(response)
        return MessageResponse(message="Signed out of this device")
    return MessageResponse(message="Device signed out")


@router.post("/mfa/setup", response_model=MfaSetupResponse)
def mfa_setup(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    secret, uri = auth_service.start_mfa_setup(db, user)
    qr = segno.make(uri, error="m").svg_data_uri(scale=5, border=2, dark="#26343B")
    return MfaSetupResponse(secret=secret, otpauth_uri=uri, qr_svg=qr)


@router.post("/mfa/enable", response_model=MessageResponse)
def mfa_enable(
    body: MfaCodeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    auth_service.enable_mfa(db, user, body.code, info.ip)
    return MessageResponse(message="Two-factor authentication enabled")


@router.post("/mfa/disable", response_model=MessageResponse)
def mfa_disable(
    body: MfaDisableRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    info: ClientInfo = Depends(client_info),
):
    auth_service.disable_mfa(db, user, body.password, body.code, info.ip)
    return MessageResponse(message="Two-factor authentication disabled")
