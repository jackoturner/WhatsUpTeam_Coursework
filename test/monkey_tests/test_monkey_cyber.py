"""Monkey tests for the cyber profile — random use never breaks the edge or the scanner.

SR-FILE-05, SR-CONF-07, SR-ERR-01: seeded and reproducible (MONKEY_SEEDS, MONKEY_STEPS).
- Random uploads (random bytes, names, sizes) always get a clean 201/413/415/422, never a 5xx, and
  ClamAV still answers afterwards.
- Random requests to the edge (methods, paths, headers) never get a 5xx or a version banner, and
  the firewall still blocks the internal port afterwards.
The login route is left out on purpose: refused logins feed Fail2ban (SR-AUTH-08).
"""

import os
import random
import socket
import string

import pytest

from conftest import CLAMAV_HOST, can_connect, upload_attachment

pytestmark = [pytest.mark.monkey, pytest.mark.cyber]

SEEDS = [int(seed) for seed in os.environ.get("MONKEY_SEEDS", "11,22,33").split(",")]
STEPS = int(os.environ.get("MONKEY_STEPS", "60"))
NAMES = [
    "notes.txt", "photo.png", "scan.pdf", "picture.jpg", "image.webp", "setup.exe", "page.html",
    "drawing.svg", "script.js", "../../etc/passwd.txt", "..\\..\\boot.ini", "noextension",
    "ünïcödé-名前.txt", " spaced name .txt", "a" * 300 + ".txt", ".hidden.txt", "double.txt.exe",
]
PATHS = [
    "/", "/login", "/conversations", "/api/health", "/api/auth/me", "/api/auth/csrf",
    "/api/conversations", "/api/conversations/1/messages", "/api/admin/users", "/api/docs",
    "/api/openapi.json", "/.env", "/.git/config", "/server-status", "/nginx_status",
    "/api/../etc/passwd", "/%2e%2e/%2e%2e/etc/passwd", "/index.html?<script>", "/api/users/0",
]
METHODS = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]


def _random_content(rng: random.Random) -> bytes:
    kind = rng.choice(["text", "bytes", "png", "pdf", "empty", "large"])
    if kind == "text":
        return "".join(rng.choice(string.printable) for _ in range(rng.randint(1, 4000))).encode()
    if kind == "png":
        return b"\x89PNG\r\n\x1a\n" + rng.randbytes(rng.randint(0, 3000))
    if kind == "pdf":
        return b"%PDF-1.7\n" + rng.randbytes(rng.randint(0, 3000))
    if kind == "empty":
        return b""
    if kind == "large":
        return b"x" * (10 * 1024 * 1024 + rng.randint(1, 1024))
    return rng.randbytes(rng.randint(1, 20000))


def _clamd_pong() -> bool:
    with socket.create_connection((CLAMAV_HOST, 3310), timeout=10) as connection:
        connection.sendall(b"zPING\0")
        return connection.recv(64) == b"PONG\0"


@pytest.mark.parametrize("seed", SEEDS)
def test_monkey_random_uploads_never_break_the_scanner(bob_api, bob_conversation, seed):
    rng = random.Random(seed)
    for step in range(max(10, STEPS // 3)):
        name, content = rng.choice(NAMES), _random_content(rng)
        response = upload_attachment(bob_api, bob_conversation, name, content)
        context = f"seed={seed} step={step} name={name!r} size={len(content)}"
        assert response.status_code in (201, 413, 415, 422), f"{response.status_code} {response.text[:200]}\n{context}"
        assert "Traceback" not in response.text and "clamd" not in response.text.lower(), context

    assert _clamd_pong(), "ClamAV stopped answering after the random uploads"


@pytest.mark.parametrize("seed", SEEDS)
def test_monkey_random_requests_never_break_the_edge(edge, edge_http, seed):
    rng = random.Random(seed)
    for step in range(STEPS):
        method, path = rng.choice(METHODS), rng.choice(PATHS)
        headers = rng.choice([{}, {"X-Forwarded-For": "1.2.3.4"}, {"Host": "evil.example"}, {"Range": "bytes=0-1"}])
        body = rng.randbytes(rng.randint(0, 500)) if method in ("POST", "PUT", "PATCH") else None
        response = edge_http.request(method, path, headers=headers, content=body)
        context = f"seed={seed} step={step} {method} {path} {headers}"
        assert response.status_code < 500, f"{response.status_code}\n{context}"
        assert response.headers.get("server", "nginx") == "nginx", f"version banner leaked\n{context}"
        assert "Traceback" not in response.text, context

    assert can_connect(edge, 443)
    assert not can_connect(edge, 8081), "the firewall must still drop the internal port"
