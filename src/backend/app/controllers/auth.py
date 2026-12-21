import base64
from io import BytesIO
from typing import Annotated

import pyotp
import qrcode
from qrcode.image.svg import SvgPathImage
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.services import account_links, account_mail, mfa, organisation_registration
from app.services.auth import (
    CSRF_COOKIE,
    COOKIE_SECURE,
    SESSION_COOKIE,
    account_link_rate_limiter,
    authenticate,
    change_password,
    create_session,
    current_user,
    login_rate_limiter,
    mfa_rate_limiter,
    registration_rate_limiter,
    request_session,
    revoke_session,
    set_csrf_cookie,
    update_display_name,
    verify_csrf,
)
from app.services.access import client_ip
from app.services.audit import identify_actor, record_event, record_platform_event
from app.views.auth import (
    AccountLinkRequest,
    ActivateOrganisationRequest,
    LoginChallengeView,
    LoginMfaRequest,
    LoginRequest,
    MfaConfirmRequest,
    MfaSetupRequest,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    RegisterOrganisationRequest,
    UserView,
    VerifyOrganisationRequest,
    user_view,
)

router = APIRouter(prefix="/auth", tags=["authentication"])
CHALLENGE_COOKIE = "authenticator_challenge"
CHALLENGE_PATH = "/api/auth/login"


@router.get("/csrf", status_code=status.HTTP_204_NO_CONTENT)
def get_csrf_token(response: Response) -> None:
    set_csrf_cookie(response)


def _finish_login(
    db: Session, user: User, response: Response, source_ip: str, *, verified: bool = False
) -> UserView:
    record_event(
        db, event_type="login_succeeded" if verified else "mfa_setup_required",
        organisation_id=user.organisation_id, actor_user_id=user.id, source_ip=source_ip,
        details="Account authenticated." if verified else "Password accepted. Authenticator setup required.",
        target_type="user", target_id=user.id,
    )
    create_session(db, user, response, mfa_verified=verified)
    response.delete_cookie(CHALLENGE_COOKIE, path=CHALLENGE_PATH, secure=COOKIE_SECURE, httponly=True)
    return user_view(user, mfa_setup_required=not verified)


@router.post("/login", response_model=UserView | LoginChallengeView, dependencies=[Depends(verify_csrf)])
def login(
    credentials: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> UserView | LoginChallengeView:
    client_id = client_ip(request)
    if not login_rate_limiter.allow(client_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please wait before trying again.",
            headers={"Retry-After": "60"},
        )

    try:
        user = authenticate(db, credentials.email, credentials.password)
    except HTTPException as error:
        if error.status_code == status.HTTP_401_UNAUTHORIZED:
            request.state.audit_reason = "credentials_rejected"
        raise
    identify_actor(request, db, user)
    if not mfa.enrolled(db, user.id):
        return _finish_login(db, user, response, client_id)
    token = account_links.issue_link(db, user, "mfa_login")
    record_event(
        db, event_type="mfa_challenge_issued", organisation_id=user.organisation_id,
        actor_user_id=user.id, source_ip=client_id, details="Password accepted. Authenticator challenge issued.",
        target_type="user", target_id=user.id,
    )
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        CHALLENGE_COOKIE, token, max_age=account_links.LINK_LIFETIMES["mfa_login"],
        httponly=True, secure=COOKIE_SECURE, samesite="lax", path=CHALLENGE_PATH,
    )
    return LoginChallengeView()


@router.post("/login/mfa", response_model=UserView, dependencies=[Depends(verify_csrf)])
def finish_mfa_login(
    payload: LoginMfaRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> UserView:
    source_ip = client_ip(request)
    if not mfa_rate_limiter.allow(source_ip):
        raise HTTPException(status_code=429, detail="Please wait before trying again.")
    token = request.cookies.get(CHALLENGE_COOKIE, "")
    user, challenge = account_links.lock_link(db, token, {"mfa_login"})
    identify_actor(request, db, user)
    if not user.is_active or user.is_invited:
        raise HTTPException(status_code=401, detail="Start sign-in again.")
    if not mfa_rate_limiter.allow(f"login-user:{user.id}"):
        raise HTTPException(status_code=429, detail="Please wait before trying again.")
    try:
        mfa.verify_authenticator(db, user, payload.code)
    except HTTPException as error:
        if error.status_code == status.HTTP_401_UNAUTHORIZED:
            request.state.audit_reason = "authenticator_rejected"
        raise
    db.delete(challenge)
    return _finish_login(db, user, response, source_ip, verified=True)


@router.post(
    "/register",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_csrf)],
)
def register(
    payload: RegisterOrganisationRequest,
    request: Request,
    background: BackgroundTasks,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    source_ip = client_ip(request)
    if not registration_rate_limiter.allow(f"register-ip:{source_ip}") or not registration_rate_limiter.allow(f"register:{payload.email}"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many registration attempts. Please wait before trying again.",
            headers={"Retry-After": "60"},
        )
    account_mail.require_mail_configuration()
    token = organisation_registration.apply(db, payload)
    if token is not None:
        record_platform_event("organisation_registration_started", "success", source_ip=source_ip)
        background.add_task(account_mail.send_account_link, payload.email, token, "verify_org")


@router.post("/register/verify", status_code=204, dependencies=[Depends(verify_csrf)])
def verify_registration(
    payload: VerifyOrganisationRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    if not registration_rate_limiter.allow(f"register-verify:{client_ip(request)}"):
        raise HTTPException(status_code=429, detail="Please wait before trying another organisation link.")
    organisation_registration.verify_email(db, payload.token)
    record_platform_event("organisation_email_verified", "success", source_ip=client_ip(request))


@router.post("/register/activate", status_code=201, response_model=UserView, dependencies=[Depends(verify_csrf)])
def activate_registration(
    payload: ActivateOrganisationRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> UserView:
    source_ip = client_ip(request)
    if not registration_rate_limiter.allow(f"register-activate:{source_ip}"):
        raise HTTPException(status_code=429, detail="Please wait before trying another organisation link.")
    user = organisation_registration.activate(db, payload, response, source_ip)
    return user_view(user, mfa_setup_required=True)


@router.get("/me", response_model=UserView)
def get_me(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> UserView:
    user, session = request_session(db, request, allow_mfa_setup=True)
    return user_view(user, mfa_setup_required=not session.mfa_verified)


@router.post("/account-link", status_code=204, dependencies=[Depends(verify_csrf)])
def complete_account_link(
    payload: AccountLinkRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    source_ip = client_ip(request)
    if not account_link_rate_limiter.allow(source_ip):
        raise HTTPException(status_code=429, detail="Please wait before trying another account link.")
    account_links.complete_link(db, payload.token, payload.password, source_ip)


@router.post("/mfa/setup", dependencies=[Depends(verify_csrf)])
def start_mfa(
    payload: MfaSetupRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    if not mfa_rate_limiter.allow(client_ip(request)):
        raise HTTPException(status_code=429, detail="Please wait before trying again.")
    user, session = request_session(db, request, allow_mfa_setup=True)
    response.headers["Cache-Control"] = "no-store"
    secret = mfa.start_setup(db, user, session, payload.password)
    provisioning_uri = pyotp.TOTP(secret).provisioning_uri(name=user.email or user.username, issuer_name="What's Up Teams")
    svg = BytesIO()
    qrcode.make(provisioning_uri, image_factory=SvgPathImage).save(svg)
    return {"secret": secret, "qr_base64": base64.b64encode(svg.getvalue()).decode("ascii")}


@router.post("/mfa/confirm", response_model=UserView, dependencies=[Depends(verify_csrf)])
def confirm_mfa(
    payload: MfaConfirmRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> UserView:
    if not mfa_rate_limiter.allow(client_ip(request)):
        raise HTTPException(status_code=429, detail="Please wait before trying again.")
    user, session = request_session(db, request, allow_mfa_setup=True)
    source_ip = client_ip(request)
    mfa.confirm_setup(db, user, session, payload.code, source_ip)
    response.headers["Cache-Control"] = "no-store"
    return _finish_login(db, user, response, source_ip, verified=True)


@router.get("/mfa/status")
def mfa_status(request: Request, db: Annotated[Session, Depends(get_db)]) -> dict[str, bool]:
    user = current_user(db, request)
    return {"enrolled": mfa.enrolled(db, user.id)}


@router.patch("/profile", response_model=UserView, dependencies=[Depends(verify_csrf)])
def update_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> UserView:
    user = current_user(db, request)
    return user_view(update_display_name(db, user, payload.display_name))


@router.post(
    "/password",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
def update_password(
    payload: PasswordChangeRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    user = current_user(db, request)
    change_password(
        db,
        user,
        payload.current_password,
        payload.new_password,
        client_ip(request),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(verify_csrf)])
def logout(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    revoke_session(db, request)
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )
    response.delete_cookie(CSRF_COOKIE, path="/", secure=COOKIE_SECURE, samesite="lax")
    response.delete_cookie(CHALLENGE_COOKIE, path=CHALLENGE_PATH, secure=COOKIE_SECURE, httponly=True)
