"""CY-02 — ClamAV scans every upload (SR-FILE-05, SR-LOG-01). Cyber profile, through the edge.

Uses the EICAR antivirus test file: harmless by design, flagged by every antivirus.
AC4 (scanner unreachable -> 503, fail closed) is a backend unit test:
src/backend/tests/test_malware_scan.py::test_cy02_ac4_upload_is_refused_when_the_scanner_is_unreachable
"""

import pytest

from conftest import MALWARE_REFUSED, eicar_test_file, upload_attachment

pytestmark = [pytest.mark.acceptance, pytest.mark.cyber]


def test_cy02_ac1_eicar_attachment_is_refused(bob_api, bob_conversation):
    response = upload_attachment(bob_api, bob_conversation, "eicar-test.txt", eicar_test_file())

    assert response.status_code == 422
    assert response.json() == {"detail": MALWARE_REFUSED}


def test_cy02_ac2_clean_attachment_is_still_accepted(bob_api, bob_conversation):
    response = upload_attachment(bob_api, bob_conversation, "clean-notes.txt", b"Meeting notes for Monday.\n")

    assert response.status_code == 201
    assert response.json()["attachments"][0]["content_type"] == "text/plain"


def test_cy02_ac3_detection_is_audited_for_the_org_admin(bob_api, admin_api, bob_conversation):
    refused = upload_attachment(bob_api, bob_conversation, "eicar-audit.txt", eicar_test_file())
    assert refused.status_code == 422

    response = admin_api.get("/api/admin/audit-events", params={"event_type": "malware_detected", "limit": 5})

    assert response.status_code == 200
    events = response.json()["events"]
    assert events, "no malware_detected audit event"
    latest = events[0]
    assert latest["actor_username"] == "bob"
    assert "Eicar" in latest["details"]
    assert "X5O" not in latest["details"], "the audit log must not contain file content (SR-LOG-02)"
