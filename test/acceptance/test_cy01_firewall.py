"""CY-01 — Linux firewall on the edge (SR-CONF-07, SR-COMM-01…03, SR-AC-05). Cyber profile.

AC1 and AC2 read evidence that test/cyber-probe.sh collected on the host (resolved compose
configuration, live nftables ruleset); AC3–AC5 probe the edge from this test container.
"""

import json
import re
import socket

import httpx
import pytest

from conftest import can_connect, probe

pytestmark = [pytest.mark.acceptance, pytest.mark.cyber]


def test_cy01_ac1_only_the_edge_publishes_80_and_443_on_loopback(edge):
    config = json.loads(probe("compose-config.json"))
    published = {name: svc["ports"] for name, svc in config["services"].items() if svc.get("ports")}

    assert list(published) == ["edge"]
    ports = published["edge"]
    assert {port["host_ip"] for port in ports} == {"127.0.0.1"}
    assert sorted(int(port["target"]) for port in ports) == [80, 443]


def test_cy01_ac2_firewall_drops_everything_but_80_and_443(edge):
    ruleset = probe("nft-ruleset.txt")
    table = ruleset.split("table inet whatsup_fw", 1)
    assert len(table) == 2, "the WhatsUp firewall table is not loaded"
    rules = table[1].split("\ntable ", 1)[0]

    assert re.search(r"hook input priority filter; policy drop;", rules)
    opened = [line.strip() for line in rules.splitlines() if "dport" in line and " accept" in line]
    assert len(opened) == 1, f"exactly one port rule may accept traffic: {opened}"
    assert re.match(r"tcp dport \{ 80, 443 \}", opened[0]), opened[0]


def test_cy01_ac3_internal_port_is_not_reachable_from_another_container(edge):
    # The health port really listens inside the edge…
    assert probe("edge-internal-health.txt").strip() == "ok"
    # …but only 443 opens from outside the edge: the firewall drops 8081.
    assert can_connect(edge, 443)
    assert not can_connect(edge, 8081)


def test_cy01_ac4_http_redirects_and_https_uses_modern_tls_with_hsts(edge, edge_tls, edge_http):
    redirect = httpx.get(f"http://{edge}/login", follow_redirects=False, timeout=10)
    assert redirect.status_code == 301
    assert redirect.headers["location"] == f"https://{edge}/login"

    with socket.create_connection((edge, 443), timeout=10) as raw:
        with edge_tls.wrap_socket(raw, server_hostname=edge) as tls:
            assert tls.version() in ("TLSv1.2", "TLSv1.3")

    hsts = edge_http.get("/").headers.get("strict-transport-security", "")
    assert re.search(r"max-age=\d{8,}", hsts), f"HSTS missing or shorter than a year: {hsts!r}"


@pytest.mark.parametrize("path", ["/api/docs", "/api/openapi.json", "/api/redoc"])
def test_cy01_ac5_framework_docs_are_not_reachable_through_the_edge(edge_http, path):
    assert edge_http.get(path).status_code == 404
