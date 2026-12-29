"""Smoke tests for the cyber profile: are the edge, the firewall guard and ClamAV up and wired?

Chain under test: client -> edge (TLS, nginx) -> FastAPI backend -> MySQL, and backend -> clamd.
Runs only with: bash test/run-tests.sh cyber
"""

import json
import socket

import httpx
import pytest

from conftest import CLAMAV_HOST, probe

pytestmark = [pytest.mark.smoke, pytest.mark.cyber]


def test_cyber_edge_redirects_http_to_https(edge):
    response = httpx.get(f"http://{edge}/", follow_redirects=False, timeout=10)

    assert response.status_code == 301
    assert response.headers["location"] == f"https://{edge}/"


def test_cyber_edge_serves_the_app_over_tls(edge_http):
    response = edge_http.get("/")

    assert response.status_code == 200
    assert '<div id="root"></div>' in response.text


def test_cyber_backend_health_through_the_edge(edge_http):
    response = edge_http.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_cyber_clamd_answers_ping(edge):
    with socket.create_connection((CLAMAV_HOST, 3310), timeout=10) as connection:
        connection.sendall(b"zPING\0")
        answer = connection.recv(64)

    assert answer == b"PONG\0"


@pytest.mark.parametrize("service", ["edge", "guard", "clamav", "backend", "database"])
def test_cyber_service_is_running_and_healthy(edge, service):
    text = probe("ps.jsonl").strip()
    rows = json.loads(text) if text.startswith("[") else [json.loads(line) for line in text.splitlines()]
    state = {row["Service"]: row for row in rows}

    assert service in state, f"{service} is not running"
    assert state[service]["State"] == "running"
    assert state[service]["Health"] in ("healthy", ""), f"{service}: {state[service]['Health']}"
