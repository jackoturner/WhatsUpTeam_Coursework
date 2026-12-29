"""Security audit filtering and organisation attachment policy in the browser."""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.acceptance


def stub_workspace(page, role, action):
    organisation = {"id": 1, "name": "Synthetic workspace", "require_confidential_attachments": False}
    user = {
        "id": 1, "username": "tester", "email": "tester@example.test",
        "display_name": "Tester", "role": role, "organisation": organisation,
        "avatar_url": None, "mfa_setup_required": False,
    }
    responses = {
        "/api/auth/csrf": {},
        "/api/auth/me": user,
        "/api/admin/users": {"users": []},
        "/api/conversations": {"conversations": []},
        "/api/external/threads": {"threads": []},
    }

    def serve(route):
        url = urlsplit(route.request.url)
        if url.path in responses:
            route.fulfill(json=responses[url.path])
        else:
            action(route, url, organisation)

    page.route("**/api/**", serve)
    page.route_web_socket("**/api/ws/chat", lambda socket: None)


def test_reviewer_can_filter_denials_and_read_their_request_ids(page, live_url):
    def audit(route, url, _organisation):
        assert url.path == "/api/admin/audit-events"
        row = {
            "id": 1, "event_type": "user_update_denied", "actor_username": "employee",
            "timestamp": "2026-01-01T12:00:00Z", "source_ip": "127.0.0.1", "details": "Role update denied.",
            "outcome": "denied", "reason_code": "permission_denied", "request_id": "synthetic-request-1",
            "target_type": "user", "target_id": 2,
        }
        route.fulfill(json={"events": [row], "total": 1, "offset": 0, "limit": 50})

    stub_workspace(page, "security_reviewer", audit)
    page.goto(f"{live_url}/admin/audit?tab=audit")
    expect(page.get_by_test_id("audit-event")).to_contain_text("Request synthetic-request-1")
    with page.expect_response(lambda response: parse_qs(urlsplit(response.url).query).get("outcome") == ["denied"]):
        page.get_by_label("Filter audit outcome").select_option("denied")
    expect(page.get_by_test_id("audit-event")).to_contain_text("permission_denied")


def test_organisation_admin_can_enable_required_confidential_classification(page, live_url):
    updates = []

    def settings(route, url, organisation):
        assert url.path == "/api/admin/organisation"
        updates.append(route.request.post_data_json)
        organisation.update(**updates[-1])
        route.fulfill(json=organisation)

    stub_workspace(page, "org_admin", settings)
    page.goto(f"{live_url}/admin/organisation")
    checkbox = page.get_by_role("checkbox", name="Require confidential classification for new uploads and reshares")
    checkbox.check()
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_text("Organisation settings updated.")).to_be_visible()
    expect(checkbox).to_be_checked()
    assert updates == [{"require_confidential_attachments": True}]
