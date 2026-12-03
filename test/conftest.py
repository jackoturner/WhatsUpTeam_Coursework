"""Shared fixtures for the WhatsUpTeam smoke and acceptance suites.

LIVE_BASE_URL: the real stack (front nginx -> FastAPI -> MySQL).
Defaults target the ports published on the host, so the suites also run outside Docker.

Acceptance tests are named after the group backlog: test_fe02_ac4_... = issue FE-02,
4th acceptance-criteria checkbox.
"""

import os
import socket
import ssl
from pathlib import Path
from urllib.parse import quote

import httpx
import pytest
from playwright.sync_api import Browser, sync_playwright

LIVE_BASE_URL = os.environ.get("LIVE_BASE_URL", "http://127.0.0.1:3000").rstrip("/")

# Demo accounts created by infrastructure/database/dev/seed.sql (devtools profile) — local
# development data only, never present in a deployment (SR-AUTH-07).
DEMO_USERS = ["bob", "sample_employee", "sample_colleague", "sample_manager", "bobadmin"]
DEMO_PASSWORD = "password"


@pytest.fixture(scope="session")
def live_url() -> str:
    return LIVE_BASE_URL


@pytest.fixture(scope="session")
def http():
    with httpx.Client(timeout=10, follow_redirects=False) as client:
        yield client


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


@pytest.fixture
def page(browser: Browser):
    # A fresh context per test keeps browser cookies isolated.
    context = browser.new_context()
    new_page = context.new_page()
    new_page.set_default_timeout(10_000)
    yield new_page
    context.close()


# --- Cyber profile (compose.cyber.yaml) — run with: bash test/run-tests.sh cyber -------
# EDGE_HOST is only set by test/compose.cyber.test.yaml; without it the cyber tests are skipped.

EDGE_HOST = os.environ.get("EDGE_HOST", "")
EDGE_CA = os.environ.get("EDGE_CA", "/tls/ca.crt")
CLAMAV_HOST = os.environ.get("CLAMAV_HOST", "clamav")
CYBER_REPORTS = Path(os.environ.get("CYBER_REPORTS", "reports/cyber"))
CSRF_COOKIE = "csrf_token"
CSRF_HEADER = "X-CSRF-Token"
MALWARE_REFUSED = "The file was rejected by the malware scanner."


def eicar_test_file() -> bytes:
    """The standard, harmless antivirus test file (eicar.org): every antivirus must flag it.

    Assembled at run time so that no file of the repository is itself quarantined by the
    antivirus of a developer's laptop.
    """
    head = "X5O!P%@AP[4\PZX54(P^)7CC)7}$"
    tail = "EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    return (head + tail).encode("ascii")


def probe(name: str) -> str:
    """Evidence collected on the host by test/cyber-probe.sh before pytest starts."""
    path = CYBER_REPORTS / name
    assert path.is_file(), f"missing probe {path} — run the suite with: bash test/run-tests.sh cyber"
    return path.read_text(encoding="utf-8")


def can_connect(host: str, port: int, timeout: float = 3.0) -> bool:
    """True when a TCP connection opens (a firewall drop shows up as a timeout)."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


@pytest.fixture(scope="session")
def edge() -> str:
    if not EDGE_HOST:
        pytest.skip("cyber profile not running — use: bash test/run-tests.sh cyber")
    return EDGE_HOST


@pytest.fixture(scope="session")
def edge_tls(edge) -> ssl.SSLContext:
    # Trust only the edge's own coursework CA (SR-COMM-01): certificate checks stay on.
    return ssl.create_default_context(cafile=EDGE_CA)


def _edge_client(edge: str, edge_tls: ssl.SSLContext) -> httpx.Client:
    return httpx.Client(base_url=f"https://{edge}", verify=edge_tls, timeout=20, follow_redirects=False)


@pytest.fixture(scope="session")
def edge_http(edge, edge_tls):
    with _edge_client(edge, edge_tls) as client:
        yield client


def sign_in_api(client: httpx.Client, username: str, password: str = DEMO_PASSWORD) -> None:
    assert client.get("/api/auth/csrf").status_code == 204
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
        headers={CSRF_HEADER: client.cookies.get(CSRF_COOKIE, "")},
    )
    assert response.status_code == 200, f"sign-in as {username} failed: {response.status_code} {response.text}"


@pytest.fixture(scope="session")
def bob_api(edge, edge_tls):
    # One sign-in per session: the backend allows 5 login attempts per address and minute.
    with _edge_client(edge, edge_tls) as client:
        sign_in_api(client, "bob")
        yield client


@pytest.fixture(scope="session")
def admin_api(edge, edge_tls):
    with _edge_client(edge, edge_tls) as client:
        sign_in_api(client, "bobadmin")
        yield client


@pytest.fixture(scope="session")
def bob_conversation(bob_api) -> int:
    conversations = bob_api.get("/api/conversations").json()["conversations"]
    assert conversations, "the demo seed gives bob at least one conversation"
    return conversations[0]["id"]


def upload_attachment(client: httpx.Client, conversation_id: int, filename: str, content: bytes) -> httpx.Response:
    return client.post(
        f"/api/conversations/{conversation_id}/attachments",
        params={"confidential": "false"},
        content=content,
        headers={
            CSRF_HEADER: client.cookies.get(CSRF_COOKIE, ""),
            "Content-Type": "application/octet-stream",
            "X-File-Name": quote(filename, safe=""),
        },
    )
