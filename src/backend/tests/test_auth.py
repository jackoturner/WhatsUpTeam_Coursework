import base64
import re
import time

import pytest
import pyotp
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import app
from app.models.account_security import AccountLink, AccountMfa
from app.models.auth_session import AuthSession
from app.models.audit_event import AuditEvent
from app.models.base import Base
from app.models.organisation import Organisation
from app.models.organisation_application import OrganisationApplication
from app.models.user import User
from app.services import account_mail, organisation_registration
from app.account_operations import authorise_privileged_recovery
from app.services.auth import (
    CSRF_COOKIE,
    CSRF_HEADER,
    LOGIN_FAILURE,
    SESSION_COOKIE,
    hash_password,
    login_rate_limiter,
    registration_rate_limiter,
    token_hash,
    verify_password,
)

NEW_PASSWORD = "New test workspace password"


@pytest.fixture
def database():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        organisation = Organisation(id=1, name="Test Organisation")
        session.add(organisation)
        session.flush()
        session.add(
            User(
                id=1,
                username="testuser",
                email="testuser@sample.test",
                display_name="Test User",
                password_hash=hash_password("correct horse battery staple"),
                role="employee",
                organisation_id=organisation.id,
                avatar_url=None,
            )
        )
        session.commit()
        yield session
    engine.dispose()


@pytest.fixture
def client(database):
    def override_db():
        yield database

    login_rate_limiter.reset()
    registration_rate_limiter.reset()
    app.dependency_overrides[get_db] = override_db
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client
    app.dependency_overrides.clear()


def csrf_headers(client: TestClient) -> dict[str, str]:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 204
    token = client.cookies.get(CSRF_COOKIE)
    assert token is not None
    return {CSRF_HEADER: token}


@pytest.fixture
def registration():
    return {
        "organisation_name": "  Test Organisation  ",
        "email": "NEW.ADMIN@NEWCO.TEST",
        "business_address": "32 Registry Lane, Test District",
        "registry_jurisdiction": "Test business registry",
        "registry_number": "AB123",
    }


@pytest.fixture
def deliveries(monkeypatch):
    delivered = []
    monkeypatch.setattr(account_mail, "send_account_link", lambda *delivery: delivered.append(delivery))
    monkeypatch.setenv("MFA_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    return delivered


def activate_workspace(client, database, registration, deliveries):
    response = client.post("/api/auth/register", json=registration, headers=csrf_headers(client))
    assert response.status_code == 202, response.text
    application = database.scalar(select(OrganisationApplication))
    assert deliveries[-1][2] == "verify_org"
    verification_token = deliveries[-1][1]
    with pytest.raises(ValueError, match="verified email"):
        organisation_registration.approve(database, application.id, "Registry record A", "Verified officer A")
    assert client.post("/api/auth/register/verify", json={"token": verification_token},
                       headers=csrf_headers(client)).status_code == 204
    email, activation_token = organisation_registration.approve(database, application.id, "Registry record A", "Verified officer A")
    assert email == registration["email"].lower()
    return client.post("/api/auth/register/activate", json={
        "token": activation_token, "display_name": "  New Admin  ", "password": NEW_PASSWORD,
    }, headers=csrf_headers(client))


def enrol_authenticator(client, password):
    setup = client.post("/api/auth/mfa/setup", json={"password": password}, headers=csrf_headers(client))
    assert setup.status_code == 200, setup.text
    assert b"<svg" in base64.b64decode(setup.json()["qr_base64"])
    code = pyotp.TOTP(setup.json()["secret"]).now()
    confirmation = client.post("/api/auth/mfa/confirm", json={"code": code}, headers=csrf_headers(client))
    assert confirmation.status_code == 200, confirmation.text
    assert confirmation.json()["mfa_setup_required"] is False
    assert "recovery_code" not in confirmation.json()
    return setup.json()["secret"], code


def test_registration_creates_isolated_workspace_and_can_assign_another_admin(client, database, registration, deliveries):
    response = activate_workspace(client, database, registration, deliveries)
    assert response.status_code == 201
    owner = response.json()
    assert owner["role"] == "org_admin"
    assert owner["email"] == "new.admin@newco.test"
    assert owner["display_name"] == "New Admin"
    assert owner["organisation"]["name"] == "Test Organisation"
    assert owner["organisation"]["id"] != 1
    assert client.get("/api/auth/me").json() == owner
    stored_user = database.get(User, owner["id"])
    assert verify_password(NEW_PASSWORD, stored_user.password_hash)
    event = database.scalar(select(AuditEvent))
    assert event.event_type == "organisation_registered"
    assert event.organisation_id == owner["organisation"]["id"]
    assert NEW_PASSWORD not in event.details
    assert client.get("/api/admin/users").status_code == 401
    enrol_authenticator(client, NEW_PASSWORD)

    headers = {CSRF_HEADER: client.cookies[CSRF_COOKIE]}
    assert client.patch("/api/admin/users/1", json={"role": "org_admin"}, headers=headers).status_code == 404
    assert [user["email"] for user in client.get("/api/admin/users").json()["users"]] == ["new.admin@newco.test"]

    member = client.post(
        "/api/admin/users", headers=headers,
        json={"email": "team.admin@newco.test", "display_name": "Team Admin"},
    )
    assert member.status_code == 201
    promoted = client.patch(
        f"/api/admin/users/{member.json()['id']}", headers=headers, json={"role": "org_admin"},
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "org_admin"


def test_registration_does_not_create_application_or_reveal_taken_email(client, database, registration, deliveries):
    response = client.post(
        "/api/auth/register", json={**registration, "email": "TestUser@Sample.Test"}, headers=csrf_headers(client),
    )

    assert response.status_code == 202
    assert deliveries == []
    assert database.scalar(select(OrganisationApplication)) is None
    assert list(database.scalars(select(Organisation.id))) == [1]
    assert database.scalar(select(AuditEvent)) is None
    assert SESSION_COOKIE not in client.cookies


def test_registration_requires_csrf_token(client, registration):
    assert client.post("/api/auth/register", json=registration).status_code == 403


@pytest.mark.parametrize("invalid_fields", [
    {"organisation_id": 1},
    {"role": "org_admin"},
    {"organisation_name": "   "},
    {"password": "too-short"},
    {"email": "not-an-email"},
])
def test_invalid_registration_does_not_echo_credentials(client, database, registration, invalid_fields):
    payload = {**registration, **invalid_fields}
    response = client.post("/api/auth/register", json=payload, headers=csrf_headers(client))
    assert response.status_code == 422
    assert "too-short" not in response.text
    assert list(database.scalars(select(Organisation.id))) == [1]


def test_registration_is_rate_limited(client, registration):
    headers = csrf_headers(client)
    for _ in range(5):
        assert client.post(
            "/api/auth/register", json={**registration, "email": "testuser@sample.test"}, headers=headers,
        ).status_code == 202
    response = client.post("/api/auth/register", json=registration, headers=headers)
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"


def test_managed_domain_cannot_be_claimed_by_public_registration(client, registration, monkeypatch, deliveries):
    monkeypatch.setenv("EXTERNAL_ORGANISATION_DOMAINS", '{"sample.test":1}')
    response = client.post(
        "/api/auth/register", json={**registration, "email": "unused@sample.test"}, headers=csrf_headers(client),
    )
    assert response.status_code == 202
    assert deliveries == []


def test_email_verification_does_not_create_a_workspace_or_allow_setup(client, database, registration, deliveries):
    headers = csrf_headers(client)
    assert client.post("/api/auth/register", json=registration, headers=headers).status_code == 202
    assert client.post("/api/auth/register", json=registration, headers=headers).status_code == 202
    assert len(deliveries) == 1
    _, token, _ = deliveries[0]
    assert client.post("/api/auth/register/verify", json={"token": token}, headers=headers).status_code == 204
    assert client.post("/api/auth/register/verify", json={"token": token}, headers=headers).status_code == 400
    assert client.post("/api/auth/register/activate", json={
        "token": token, "display_name": "Applicant", "password": NEW_PASSWORD,
    }, headers=headers).status_code == 400
    assert list(database.scalars(select(Organisation.id))) == [1]
    assert SESSION_COOKIE not in client.cookies


def test_password_hash_is_adaptive_and_verifies_without_storing_plaintext():
    stored_hash = hash_password("a strong password")

    assert stored_hash.startswith("pbkdf2_sha256$600000$")
    assert stored_hash != "a strong password"
    assert verify_password("a strong password", stored_hash)
    assert not verify_password("wrong password", stored_hash)
    assert hash_password("a strong password") != stored_hash


def test_login_sets_secure_session_and_authenticated_user_is_retrievable(client, database):
    response = client.post(
        "/api/auth/login",
        json={"email": "  TESTUSER@SAMPLE.TEST  ", "password": "correct horse battery staple"},
        headers=csrf_headers(client),
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "username": "testuser",
        "email": "testuser@sample.test",
        "display_name": "Test User",
        "role": "employee",
        "organisation": {"id": 1, "name": "Test Organisation", "require_confidential_attachments": False},
        "avatar_url": None,
        "mfa_setup_required": True,
    }
    session_cookie = response.headers["set-cookie"]
    assert "session_token=" in session_cookie
    assert "httponly" in session_cookie.lower()
    assert "secure" in session_cookie.lower()
    assert re.search(r"max-age=\d+", session_cookie, re.IGNORECASE)
    assert database.scalar(select(AuthSession)).token_hash != client.cookies[SESSION_COOKIE]

    me_response = client.get("/api/auth/me")
    assert me_response.status_code == 200
    assert me_response.json()["mfa_setup_required"] is True
    assert me_response.json()["username"] == "testuser"
    assert database.scalar(select(User)).password_hash.startswith("pbkdf2_sha256$")
    assert client.get("/api/conversations").status_code == 401


def test_privileged_enrolment_and_sign_in_require_authenticator(client, database, registration, deliveries):
    created = activate_workspace(client, database, registration, deliveries)
    assert created.status_code == 201
    assert created.json()["mfa_setup_required"]
    assert client.get("/api/admin/users").status_code == 401
    secret, code = enrol_authenticator(client, NEW_PASSWORD)
    factor = database.get(AccountMfa, created.json()["id"])
    assert factor.recovery_hash is None
    legacy_code = "retired-test-backup-code-example"
    factor.recovery_hash = token_hash(legacy_code)
    database.commit()
    assert not client.get("/api/auth/me").json()["mfa_setup_required"]
    assert client.get("/api/admin/users").status_code == 200
    assert client.post("/api/auth/logout", headers=csrf_headers(client)).status_code == 204
    credentials = {"email": registration["email"], "password": NEW_PASSWORD}
    denied = client.post("/api/auth/login", json={**credentials, "password": "wrong password"}, headers=csrf_headers(client))
    assert denied.status_code == 401
    assert "authenticator_challenge" not in client.cookies
    assert client.post("/api/auth/login", json=credentials, headers=csrf_headers(client)).json() == {"mfa_required": True}
    assert SESSION_COOKIE not in client.cookies
    assert client.get("/api/admin/users").status_code == 401
    assert client.post("/api/auth/login/mfa", json={"code": code}, headers=csrf_headers(client)).status_code == 401
    assert client.post("/api/auth/login/mfa", json={"code": legacy_code}, headers=csrf_headers(client)).status_code == 422
    assert client.get("/api/admin/users").status_code == 401
    current_code = pyotp.TOTP(secret).at(int(time.time()) + 30)
    verified = client.post("/api/auth/login/mfa", json={"code": current_code}, headers=csrf_headers(client))
    assert verified.status_code == 200, verified.text
    assert client.get("/api/admin/users").status_code == 200


def test_employee_authenticator_sign_in_uses_password_then_current_code(client, deliveries):
    credentials = {"email": "testuser@sample.test", "password": "correct horse battery staple"}
    assert client.post("/api/auth/login", json=credentials, headers=csrf_headers(client)).status_code == 200
    secret, _ = enrol_authenticator(client, credentials["password"])
    assert client.post("/api/auth/logout", headers=csrf_headers(client)).status_code == 204
    password_step = client.post("/api/auth/login", json=credentials, headers=csrf_headers(client))
    assert password_step.json() == {"mfa_required": True}
    assert client.get("/api/auth/me").status_code == 401
    code = pyotp.TOTP(secret).at(int(time.time()) + 30)
    verified = client.post("/api/auth/login/mfa", json={"code": code}, headers=csrf_headers(client))
    assert verified.status_code == 200, verified.text
    assert not verified.json()["mfa_setup_required"]
    assert client.get("/api/auth/me").json()["email"] == credentials["email"]
    assert client.post("/api/auth/login/mfa", json={"code": code}, headers=csrf_headers(client)).status_code == 400


def test_invitation_is_single_use_and_self_service_recovery_is_retired(client, database, registration, deliveries):
    assert activate_workspace(client, database, registration, deliveries).status_code == 201
    enrol_authenticator(client, NEW_PASSWORD)
    email = "new.hire@newco.test"
    invite = client.post("/api/admin/users", json={"email": email, "display_name": "New Hire"},
                         headers=csrf_headers(client))
    assert invite.status_code == 201
    assert invite.json()["is_invited"] and not invite.json()["is_active"]
    password = "a new employee password"
    token = deliveries[-1][1]
    assert deliveries[-1][::2] == (email, "invite")
    activate = {"token": token, "password": password}
    assert client.post("/api/auth/account-link", json=activate, headers=csrf_headers(client)).status_code == 204
    assert client.post("/api/auth/account-link", json=activate, headers=csrf_headers(client)).status_code == 400
    assert client.post("/api/auth/login", json={"email": email, "password": password},
                       headers=csrf_headers(client)).status_code == 200
    enrol_authenticator(client, password)
    user_id = invite.json()["id"]
    for purpose in ("reset", "self_reset"):
        retired_token = f"retired-{purpose}-link-for-this-test"
        database.add(AccountLink(
            user_id=user_id, purpose=purpose, token_hash=token_hash(retired_token),
            expires_at=int(time.time()) + 300,
        ))
        database.commit()
        assert client.post("/api/auth/account-link", json={
            "token": retired_token, "password": "an unauthorised replacement password",
        }, headers=csrf_headers(client)).status_code == 400
    assert client.post("/api/auth/recovery", headers=csrf_headers(client)).status_code == 404
    assert client.post("/api/auth/recovery/complete", headers=csrf_headers(client)).status_code == 404
    assert client.get("/api/auth/me").status_code == 200


@pytest.mark.parametrize("previously_enrolled", [False, True])
def test_it_recovery_requires_fresh_employee_mfa(client, database, registration, deliveries, previously_enrolled):
    owner = activate_workspace(client, database, registration, deliveries).json()
    enrol_authenticator(client, NEW_PASSWORD)
    email = "it-help@newco.test"
    invited = client.post("/api/admin/users", json={"email": email, "display_name": "Employee"},
                          headers=csrf_headers(client)).json()
    with TestClient(app, base_url="https://testserver", client=("192.0.2.10", 50000)) as employee:
        assert employee.post("/api/auth/account-link", json={
            "token": deliveries[-1][1], "password": NEW_PASSWORD,
        }, headers=csrf_headers(employee)).status_code == 204
        start = employee.post("/api/auth/login", json={"email": email, "password": NEW_PASSWORD},
                              headers=csrf_headers(employee))
        assert start.json()["mfa_setup_required"] is True
        old_secret = None
        if previously_enrolled:
            old_secret, _ = enrol_authenticator(employee, NEW_PASSWORD)
        assert client.post(f"/api/admin/users/{owner['id']}/recovery",
                           json={"verification_reference": "IT-42"}, headers=csrf_headers(client)).status_code == 404
        issued = client.post(f"/api/admin/users/{invited['id']}/recovery",
                             json={"verification_reference": "IT-42"}, headers=csrf_headers(client))
        assert issued.status_code == 202, issued.text
        assert deliveries[-1][::2] == (email, "it_reset")
        new_password = "New password after contacting IT"
        assert employee.post("/api/auth/account-link", json={
            "token": deliveries[-1][1], "password": new_password,
        }, headers=csrf_headers(employee)).status_code == 204
        assert employee.get("/api/auth/me").status_code == 401
        recovered = employee.post("/api/auth/login", json={"email": email, "password": new_password},
                                  headers=csrf_headers(employee))
        assert recovered.status_code == 200, recovered.text
        assert recovered.json()["mfa_setup_required"] is True
        assert employee.get("/api/conversations").status_code == 401
        new_secret, _ = enrol_authenticator(employee, new_password)
        assert new_secret != old_secret
        assert employee.get("/api/conversations").status_code == 200


def test_operator_recovery_requires_privileged_reenrollment(client, database, registration, deliveries):
    owner = activate_workspace(client, database, registration, deliveries).json()
    enrol_authenticator(client, NEW_PASSWORD)
    with pytest.raises(ValueError, match="distinct"):
        authorise_privileged_recovery(database, owner["email"], "CASE-1", "CASE-1")
    email, token = authorise_privileged_recovery(database, owner["email"], "Identity CASE-1", "Approval CASE-2")
    new_password = "Recovered organisation administrator password"
    reset = client.post("/api/auth/account-link", json={"token": token, "password": new_password},
                        headers=csrf_headers(client))
    assert reset.status_code == 204, reset.text
    recovered = client.post("/api/auth/login", json={"email": email, "password": new_password},
                            headers=csrf_headers(client))
    assert recovered.json()["mfa_setup_required"] is True
    assert client.get("/api/admin/users").status_code == 401


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("testuser@sample.test", "wrong password"),
        ("unknownuser@sample.test", "wrong password"),
        ("testuser", "correct horse battery staple"),
    ],
)
def test_invalid_credentials_have_the_same_safe_response(client, email, password):
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers=csrf_headers(client),
    )

    assert response.status_code == 401
    assert response.json() == {"detail": LOGIN_FAILURE}


def test_unauthenticated_user_is_rejected(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication required."}


def test_login_requires_csrf_token(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "testuser@sample.test", "password": "correct horse battery staple"},
    )

    assert response.status_code == 403


def test_logout_revokes_database_session_and_clears_cookies(client, database):
    client.post(
        "/api/auth/login",
        json={"email": "testuser@sample.test", "password": "correct horse battery staple"},
        headers=csrf_headers(client),
    )
    csrf_token = client.cookies.get(CSRF_COOKIE)

    response = client.post("/api/auth/logout", headers={CSRF_HEADER: csrf_token})

    assert response.status_code == 204
    assert database.scalar(select(AuthSession)) is None
    assert client.get("/api/auth/me").status_code == 401
    event = database.scalar(select(AuditEvent).where(AuditEvent.event_type == "logout"))
    assert event.outcome == "success"
    assert event.request_id == response.headers["x-request-id"]


def test_rejected_sign_in_is_audited_without_credentials(client, database, caplog):
    email = "unrecognised@sample.test"
    password = "synthetic invalid password"
    response = client.post(
        "/api/auth/login", json={"email": email, "password": password}, headers=csrf_headers(client),
    )

    assert response.status_code == 401
    assert database.scalar(select(AuditEvent)) is None
    assert "login_failed" in caplog.text
    assert "credentials_rejected" in caplog.text
    assert response.headers["x-request-id"] in caplog.text
    assert email not in caplog.text
    assert password not in caplog.text


def test_authenticated_user_can_update_their_display_name(client, database):
    client.post(
        "/api/auth/login",
        json={"email": "testuser@sample.test", "password": "correct horse battery staple"},
        headers=csrf_headers(client),
    )
    enrol_authenticator(client, "correct horse battery staple")

    response = client.patch(
        "/api/auth/profile",
        json={"display_name": "  Updated Name  "},
        headers=csrf_headers(client),
    )

    assert response.status_code == 200
    assert response.json()["display_name"] == "Updated Name"
    assert database.scalar(select(User)).display_name == "Updated Name"
    assert client.patch(
        "/api/auth/profile",
        json={"display_name": " "},
        headers=csrf_headers(client),
    ).status_code == 422


def test_password_change_requires_current_password_and_revokes_sessions(client, database):
    client.post(
        "/api/auth/login",
        json={"email": "testuser@sample.test", "password": "correct horse battery staple"},
        headers=csrf_headers(client),
    )
    enrol_authenticator(client, "correct horse battery staple")

    response = client.post(
        "/api/auth/password",
        json={
            "current_password": "correct horse battery staple",
            "new_password": "a different strong password",
        },
        headers=csrf_headers(client),
    )

    assert response.status_code == 204
    assert database.scalar(select(AuthSession)) is None
    assert client.get("/api/auth/me").status_code == 401
    assert verify_password("a different strong password", database.scalar(select(User)).password_hash)

    old_password = client.post(
        "/api/auth/login",
        json={"email": "testuser@sample.test", "password": "correct horse battery staple"},
        headers=csrf_headers(client),
    )
    new_password = client.post(
        "/api/auth/login",
        json={"email": "testuser@sample.test", "password": "a different strong password"},
        headers=csrf_headers(client),
    )

    assert old_password.status_code == 401
    assert new_password.status_code == 200


def test_password_change_rejects_wrong_current_and_weak_or_reused_password(client):
    client.post(
        "/api/auth/login",
        json={"email": "testuser@sample.test", "password": "correct horse battery staple"},
        headers=csrf_headers(client),
    )
    enrol_authenticator(client, "correct horse battery staple")

    wrong_current = client.post(
        "/api/auth/password",
        json={"current_password": "wrong password", "new_password": "a different strong password"},
        headers=csrf_headers(client),
    )
    weak_new = client.post(
        "/api/auth/password",
        json={"current_password": "correct horse battery staple", "new_password": "short"},
        headers=csrf_headers(client),
    )
    same_new = client.post(
        "/api/auth/password",
        json={
            "current_password": "correct horse battery staple",
            "new_password": "correct horse battery staple",
        },
        headers=csrf_headers(client),
    )

    assert wrong_current.status_code == 403
    assert weak_new.status_code == 422
    assert same_new.status_code == 422


def test_expired_session_is_rejected_and_removed(client, database):
    client.post(
        "/api/auth/login",
        json={"email": "testuser@sample.test", "password": "correct horse battery staple"},
        headers=csrf_headers(client),
    )
    session = database.scalar(select(AuthSession))
    assert session is not None
    session.expires_at = 0
    database.commit()

    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert database.scalar(select(AuthSession)) is None


def test_login_attempts_are_rate_limited(client):
    headers = csrf_headers(client)
    for _ in range(5):
        response = client.post(
            "/api/auth/login",
            json={"email": "unknownuser@sample.test", "password": "wrong password"},
            headers=headers,
        )
        assert response.status_code == 401

    limited_response = client.post(
        "/api/auth/login",
        json={"email": "testuser@sample.test", "password": "correct horse battery staple"},
        headers=headers,
    )

    assert limited_response.status_code == 429
    assert limited_response.headers["retry-after"] == "60"
