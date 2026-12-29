from http.cookies import SimpleCookie

import pytest
from cryptography.fernet import Fernet
from fastapi import Response
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User
from app.services import account_mail, auth
from app.services.auth import account_link_rate_limiter, mfa_rate_limiter


@pytest.fixture(autouse=True)
def local_account_configuration(monkeypatch):
    account_link_rate_limiter.reset()
    mfa_rate_limiter.reset()
    monkeypatch.setenv("MFA_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    monkeypatch.setenv("APP_PUBLIC_URL", "https://testserver")
    monkeypatch.setenv("SMTP_HOST", "smtp.test")
    monkeypatch.setenv("SMTP_FROM", "accounts@sample.test")
    monkeypatch.setattr(account_mail, "send_account_link", lambda *_: None)


@pytest.fixture
def signed_in_client():
    """Provide a verified session for tests focused on authorization after sign-in."""
    def make_client(app, db: Session, user: User) -> TestClient:
        client = TestClient(app, base_url="https://testserver")
        response = Response()
        auth.create_session(db, user, response, mfa_verified=True)
        for name, value in response.raw_headers:
            if name == b"set-cookie":
                for cookie_name, cookie in SimpleCookie(value.decode("ascii")).items():
                    client.cookies.set(cookie_name, cookie.value)
        return client

    return make_client
