"""Oversized uploads show useful feedback at the file library."""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.acceptance


@pytest.mark.parametrize("response_type", ["text/html", "application/json"])
def test_file_upload_displays_the_same_message_for_proxy_and_api_413(page, live_url, response_type):
    user = {
        "id": 1, "username": "tester", "email": "tester@sample.test",
        "display_name": "Tester", "role": "employee", "avatar_url": None,
        "organisation": {"id": 1, "name": "Synthetic test workspace"},
        "mfa_setup_required": False,
    }
    responses = {
        "/api/auth/csrf": {},
        "/api/auth/me": user,
        "/api/conversations": {"conversations": [{"id": 1, "kind": "direct", "name": "Jordan"}]},
        "/api/conversations/1/attachments": {"files": []},
        "/api/external/threads": {"threads": []},
    }
    uploads = []

    def serve_api(route):
        path = urlsplit(route.request.url).path
        if path == "/api/conversations/1/attachments" and route.request.method == "POST":
            uploads.append(route.request.post_data_buffer)
            body = '<h1>Request Entity Too Large</h1>' if response_type == "text/html" else '{"detail":"Size limit"}'
            route.fulfill(status=413, content_type=response_type, body=body)
            return
        route.fulfill(json=responses[path])

    page.route("**/api/**", serve_api)
    page.route_web_socket("**/api/ws/chat", lambda socket: None)
    page.goto(f"{live_url}/files")
    page.get_by_role("button", name="Upload file").click()
    dialog = page.get_by_role("dialog", name="Upload attachment")
    dialog.get_by_label("Share with").select_option(label="Jordan")
    dialog.get_by_role("radio", name="Confidential", exact=True).check()
    submit = dialog.get_by_role("button", name="Upload attachment")
    file = dialog.locator("input[type=file]")
    message = dialog.get_by_role("alert")

    file.set_input_files({"name": "large.txt", "mimeType": "text/plain", "buffer": b"x" * (10 * 1024 * 1024 + 1)})
    expect(message).to_have_text("File exceeds the maximum allowed size.")
    expect(submit).to_be_disabled()
    assert not uploads

    file.set_input_files({"name": "note.txt", "mimeType": "text/plain", "buffer": b"synthetic test"})
    submit.click()
    expect(message).to_have_text("File exceeds the maximum allowed size.")
    expect(submit).to_be_enabled()
    assert uploads == [b"synthetic test"]

    file.set_input_files({"name": "replacement.txt", "mimeType": "text/plain", "buffer": b"replacement"})
    expect(message).to_have_count(0)
