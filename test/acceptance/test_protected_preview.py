"""Confidential attachment actions launch the Windows viewer without embedding file data."""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.acceptance
PREVIEW = "/api/conversations/1/attachments/7/preview"


@pytest.mark.parametrize("in_companion", [False, True])
def test_confidential_preview_hands_off_without_requesting_the_file(page, live_url, in_companion):
    timestamp = "2026-01-01T12:00:00Z"
    user = {
        "id": 1, "username": "tester", "email": "tester@example.test",
        "display_name": "Tester", "role": "employee", "avatar_url": None,
        "organisation": {"id": 1, "name": "Synthetic workspace"},
        "mfa_setup_required": False,
    }
    response_by_path = {
        "/api/auth/csrf": {},
        "/api/auth/me": user,
        "/api/conversations": {"conversations": [{"id": 1, "kind": "direct", "name": "Jordan"}]},
        "/api/conversations/1/attachments": {"files": [{
            "id": 7, "filename": "confidential.pdf", "content_type": "application/pdf",
            "size_bytes": 1024, "is_confidential": True, "created_at": timestamp,
            "can_download": False, "download_url": None, "preview_url": PREVIEW,
        }]},
        "/api/external/threads": {"threads": []},
    }
    preview_requests = []

    def serve(route):
        path = urlsplit(route.request.url).path
        if path == PREVIEW:
            preview_requests.append(route.request.url)
            route.abort()
        else:
            route.fulfill(json=response_by_path[path])

    if in_companion:
        page.add_init_script("""
            window.viewerMessages = [];
            window.chrome ??= {};
            window.chrome.webview = { postMessage: (message) => window.viewerMessages.push(message) };
        """)
    page.route("**/api/**", serve)
    page.route_web_socket("**/api/ws/chat", lambda socket: None)
    page.goto(f"{live_url}/files")

    if in_companion:
        page.get_by_role("button", name="Protected preview", exact=True).click()
        assert page.evaluate("window.viewerMessages") == [
            {"type": "workspace-ready"},
            {"type": "open-confidential-preview", "path": PREVIEW},
        ]
    else:
        link = page.get_by_role("link", name="Protected preview", exact=True)
        expect(link).to_be_visible()
        destination = urlsplit(link.get_attribute("href"))
        assert (destination.scheme, destination.netloc, destination.path) == ("whatsupteam-preview", "open", PREVIEW)
        assert parse_qs(destination.query) == {"origin": [live_url]}

    expect(page.locator("iframe")).to_have_count(0)
    assert not preview_requests
