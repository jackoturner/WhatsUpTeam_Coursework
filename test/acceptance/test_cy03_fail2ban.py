"""CY-03 — Fail2ban bans at the firewall (SR-AUTH-08). Cyber profile.

These tests prove the mechanism with evidence collected by test/cyber-probe.sh on the host:
- the jail settings and status (fail2ban-client),
- the filter against a fixed sample log (fail2ban-regex, test/cyber/f2b-sample-access.txt),
- the ban action: the probe bans the fixed address of probe-a, then probe-a and probe-b each
  try one HTTPS request to the edge, then the probe lifts the ban.
The end-to-end "wrong passwords until banned" check is the human-executed step EH-03.
"""

import json
import re

import pytest

from conftest import probe

pytestmark = [pytest.mark.acceptance, pytest.mark.cyber]


def _ban_check() -> dict:
    return json.loads(probe("ban-check.json"))


def test_cy03_ac1_login_jail_is_running_with_the_agreed_limits(edge):
    status = probe("f2b-status.txt")
    assert "Status for the jail: whatsup-login" in status
    assert "/var/log/edge/access.log" in status

    settings = probe("f2b-settings.txt").split()
    assert settings == ["10", "300", "600"], "maxretry 10, findtime 5 min, bantime 10 min"


def test_cy03_ac2_filter_counts_refused_logins_only(edge):
    summary = re.search(r"Lines: (\d+) lines, (\d+) ignored, (\d+) matched, (\d+) missed", probe("f2b-regex.txt"))
    assert summary, "fail2ban-regex summary not found"
    lines, ignored, matched, missed = (int(value) for value in summary.groups())

    # Sample: 3 refused logins (401, 403, 429) and 4 other requests.
    assert (lines, ignored, matched, missed) == (7, 0, 3, 4)


def test_cy03_ac3_banned_address_cannot_connect(edge):
    check = _ban_check()

    assert check["before_ban"] == "200", "probe-a must reach the edge before the ban"
    assert check["banned"] == "000", "a banned address must not get any HTTP answer"
    assert check["banned_address"] in check["ban_list"]


def test_cy03_ac4_other_address_keeps_working_and_unban_restores_access(edge):
    check = _ban_check()

    assert check["other_while_banned"] == "200"
    assert check["after_unban"] == "200"
