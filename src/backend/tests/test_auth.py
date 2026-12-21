import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import app
from app.models.auth_session import AuthSession
from app.models.audit_event import AuditEvent
from app.models.base import Base
from app.models.organisation import Organisation
from app.models.user import User
from app.services.auth import (
    CSRF_COOKIE,
    CSRF_HEADER,
    LOGIN_FAILURE,
    SESSION_COOKIE,
    hash_password,
    login_rate_limiter,
    registration_rate_limiter,
    verify_password,
)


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
        "display_name": "  New Admin  ",
        "email": "NEW.ADMIN@NEWCO.TEST",
        "password": "New test workspace password",
    }


def test_registration_creates_isolated_workspace_and_can_assign_another_admin(client, database, registration):
    response = client.post("/api/auth/register", json=registration, headers=csrf_headers(client))

    assert response.status_code == 201
    owner = response.json()
    assert owner["role"] == "org_admin"
    assert owner["email"] == "new.admin@newco.test"
    assert owner["display_name"] == "New Admin"
    assert owner["organisation"]["name"] == "Test Organisation"
    assert owner["organisation"]["id"] != 1
    assert client.get("/api/auth/me").json() == owner
    stored_user = database.get(User, owner["id"])
    assert verify_password(registration["password"], stored_user.password_hash)
    event = database.scalar(select(AuditEvent))
    assert event.event_type == "organisation_registered"
    assert event.organisation_id == owner["organisation"]["id"]
    assert registration["password"] not in event.details

    headers = {CSRF_HEADER: client.cookies[CSRF_COOKIE]}
    assert client.patch("/api/admin/users/1", json={"role": "org_admin"}, headers=headers).status_code == 404
    assert [user["email"] for user in client.get("/api/admin/users").json()["users"]] == ["new.admin@newco.test"]

    member = client.post(
        "/api/admin/users", headers=headers,
        json={"email": "team.admin@newco.test", "display_name": "Team Admin", "password": "Another workspace password"},
    )
    assert member.status_code == 201
    promoted = client.patch(
        f"/api/admin/users/{member.json()['id']}", headers=headers, json={"role": "org_admin"},
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "org_admin"


def test_registration_rolls_back_new_organisation_when_email_is_taken(client, database, registration):
    response = client.post(
        "/api/auth/register", json={**registration, "email": "TestUser@Sample.Test"}, headers=csrf_headers(client),
    )

    assert response.status_code == 409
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
    assert payload["password"] not in response.text
    assert list(database.scalars(select(Organisation.id))) == [1]


def test_registration_is_rate_limited(client, registration):
    headers = csrf_headers(client)
    for _ in range(5):
        assert client.post(
            "/api/auth/register", json={**registration, "email": "testuser@sample.test"}, headers=headers,
        ).status_code == 409
    response = client.post("/api/auth/register", json=registration, headers=headers)
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"


def test_managed_domain_cannot_be_claimed_by_public_registration(client, registration, monkeypatch):
    monkeypatch.setenv("EXTERNAL_ORGANISATION_DOMAINS", '{"sample.test":1}')
    response = client.post(
        "/api/auth/register", json={**registration, "email": "unused@sample.test"}, headers=csrf_headers(client),
    )
    assert response.status_code == 403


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
        "organisation": {"id": 1, "name": "Test Organisation"},
        "avatar_url": None,
    }
    session_cookie = response.headers["set-cookie"]
    assert "session_token=" in session_cookie
    assert "httponly" in session_cookie.lower()
    assert "secure" in session_cookie.lower()
    assert re.search(r"max-age=\d+", session_cookie, re.IGNORECASE)
    assert database.scalar(select(AuthSession)).token_hash != client.cookies[SESSION_COOKIE]

    me_response = client.get("/api/auth/me")
    assert me_response.status_code == 200
    assert me_response.json()["username"] == "testuser"
    assert database.scalar(select(User)).password_hash.startswith("pbkdf2_sha256$")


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


def test_authenticated_user_can_update_their_display_name(client, database):
    client.post(
        "/api/auth/login",
        json={"email": "testuser@sample.test", "password": "correct horse battery staple"},
        headers=csrf_headers(client),
    )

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
