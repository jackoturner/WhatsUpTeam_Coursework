"""Verify incoming chat activity in the browser with deterministic API responses."""

import json
import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.acceptance


def test_messages_show_unread_badges_and_refresh_the_open_conversation(page, live_url):
    timestamp = "2026-01-01T10:00:00+00:00"
    messages = []
    chat = {
        "id": 1, "kind": "direct", "name": "Jordan",
        "last_message": None, "last_message_at": None,
        "last_message_id": None, "last_received_message_id": None,
    }
    external = {
        "id": 1, "contact": "Sam", "address": "sam@example.test",
        "status": "accepted", "incoming": False,
        "last_message": None, "last_message_at": None,
        "last_message_id": None, "last_received_message_id": None,
    }
    user = {
        "id": 2, "username": "recipient", "email": "recipient@sample.test",
        "display_name": "Recipient", "role": "employee", "avatar_url": None,
        "organisation": {"id": 1, "name": "Test organisation"},
        "mfa_setup_required": False,
    }
    responses = {
        "/api/auth/csrf": {},
        "/api/auth/me": user,
        "/api/contacts": {"contacts": []},
        "/api/conversations": {"conversations": [chat]},
        "/api/conversations/1/messages": {"messages": messages},
        "/api/conversations/1/attachments": {"files": []},
        "/api/groups": {"groups": []},
        "/api/external/threads": {"domain": "sample.test", "threads": [external]},
        "/api/external/threads/1/messages": [
            {"id": 1, "body": "External update", "created_at": timestamp, "is_mine": False},
        ],
    }

    def serve_api(route):
        route.fulfill(json=responses[urlsplit(route.request.url).path])

    sockets = []

    def connect(socket):
        sockets.append(socket)

    page.route("**/api/**", serve_api)
    page.route_web_socket(re.compile(r"/api/ws/chat$"), connect)
    page.clock.install()
    page.goto(f"{live_url}/contacts")
    page.get_by_role("link", name="Messages", exact=True).click()
    expect(page.get_by_text("No messages yet.", exact=False)).to_be_visible()
    page.get_by_role("link", name="Contacts", exact=True).click()

    def send_chat(body, *, is_mine=False):
        message_id = len(messages) + 1
        message = {
            "id": message_id, "conversation_id": 1, "body": body,
            "author_name": "Recipient" if is_mine else "Jordan",
            "created_at": timestamp, "attachments": [], "is_mine": is_mine,
        }
        messages.append(message)
        chat.update(last_message=body, last_message_at=timestamp, last_message_id=message_id)
        if not is_mine:
            chat["last_received_message_id"] = message_id
        assert len(sockets) == 1
        sockets[0].send(json.dumps({"type": "message.created", "message": message}))

    send_chat("Can you review this?")
    nav_badge = page.get_by_role("link", name="Messages, 1 unread conversation", exact=True)
    expect(nav_badge).to_be_visible()
    nav_badge.click()
    row = page.get_by_role("button", name=re.compile("Jordan.*Unread"))
    expect(row).to_be_visible()
    row.click()
    thread = page.get_by_role("region", name="Conversation Jordan")
    expect(thread.get_by_text("Can you review this?", exact=True)).to_be_visible()
    expect(nav_badge).to_have_count(0)

    send_chat("Here is the follow-up.")
    expect(thread.get_by_text("Here is the follow-up.", exact=True)).to_be_visible()
    expect(nav_badge).to_have_count(0)

    page.get_by_role("link", name="Contacts", exact=True).click()
    send_chat("My own message from another tab.", is_mine=True)
    external.update(last_message="External update", last_message_at=timestamp,
                    last_message_id=1, last_received_message_id=1)
    page.clock.fast_forward(8000)
    expect(nav_badge).to_be_visible()
    nav_badge.click()
    expect(page.get_by_role("button", name=re.compile("Jordan.*My own message"))).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("Sam.*External update.*Unread"))).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("Jordan.*Unread"))).to_have_count(0)
    page.get_by_role("button", name=re.compile("Sam.*Unread")).click()
    external_thread = page.get_by_role("list", name="External conversation")
    expect(external_thread.get_by_text("External update", exact=True)).to_be_visible()
    expect(nav_badge).to_have_count(0)
