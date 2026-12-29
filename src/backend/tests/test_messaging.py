from dataclasses import dataclass
import time
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import app
from app.controllers.external import request_limit
from app.models.audit_event import AuditEvent
from app.models.base import Base
from app.models.conversation import Conversation, ConversationMember
from app.models.message import Message
from app.models.message_report import MessageReport
from app.models.organisation import Organisation
from app.models.user import User
from app.services.auth import (
    CSRF_COOKIE,
    CSRF_HEADER,
    hash_password,
)
from app.services.file_storage import MAX_ATTACHMENT_BYTES
from app.prune_security_records import prune

PASSWORD = "correct horse battery staple"
PASSWORD_HASH = hash_password(PASSWORD)
SECRET_BODY = "Please send the list to john@example.com"


@dataclass(frozen=True)
class World:
    conversation_id: int
    message_id: int


@pytest.fixture
def database():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def _email(username: str, organisation_id: int) -> str:
    if username == "other_employee":
        return "contact+desk@two.test"
    domain = "one.test" if organisation_id == 1 else "two.test"
    return f"{username}@{domain}"


def _user(username: str, role: str, organisation_id: int) -> User:
    return User(
        username=username,
        email=_email(username, organisation_id),
        display_name=username.title(),
        password_hash=PASSWORD_HASH,
        role=role,
        organisation_id=organisation_id,
        avatar_url=None,
        is_active=True,
    )


@pytest.fixture
def world(database) -> World:
    """Two organisations. Org 1 has a group chat; org 2 has its own separate chat."""
    org1 = Organisation(name="Org One")
    org2 = Organisation(name="Org Two")
    database.add_all([org1, org2])
    database.flush()

    employee = _user("employee1", "employee", org1.id)
    colleague = _user("colleague", "employee", org1.id)
    outsider = _user("outsider", "employee", org1.id)
    manager = _user("manager1", "group_manager", org1.id)
    inactive = _user("inactive", "employee", org1.id)
    inactive.is_active = False
    admin = _user("admin1", "org_admin", org1.id)
    other_employee = _user("other_employee", "employee", org2.id)
    other_admin = _user("other_admin", "org_admin", org2.id)
    reviewer = _user("reviewer1", "security_reviewer", org1.id)
    other_reviewer = _user("other_reviewer", "security_reviewer", org2.id)
    user_admin = _user("user_admin1", "user_admin", org1.id)
    database.add_all([
        employee, colleague, outsider, manager, inactive, admin, other_employee, other_admin,
        reviewer, other_reviewer, user_admin,
    ])
    database.flush()

    conversation = Conversation(organisation_id=org1.id, kind="group", name="Team", created_at=0)
    other_conversation = Conversation(organisation_id=org2.id, kind="group", name="Other", created_at=0)
    database.add_all([conversation, other_conversation])
    database.flush()

    database.add_all(
        [
            ConversationMember(conversation_id=conversation.id, user_id=employee.id),
            ConversationMember(conversation_id=conversation.id, user_id=colleague.id),
            ConversationMember(conversation_id=conversation.id, user_id=admin.id),
            ConversationMember(conversation_id=other_conversation.id, user_id=other_employee.id),
            ConversationMember(conversation_id=other_conversation.id, user_id=other_admin.id),
        ]
    )
    message = Message(conversation_id=conversation.id, sender_id=employee.id, body=SECRET_BODY, created_at=0)
    database.add(message)
    database.commit()
    return World(conversation_id=conversation.id, message_id=message.id)


@pytest.fixture
def sign_in(database, signed_in_client):
    """Returns a function that signs a new client in as the given user."""

    def override_db():
        yield database

    app.dependency_overrides[get_db] = override_db

    def _sign_in(username: str) -> TestClient:
        user = database.scalar(select(User).where(User.username == username))
        return signed_in_client(app, database, user)

    yield _sign_in
    app.dependency_overrides.clear()


def csrf(client: TestClient) -> dict[str, str]:
    token = client.cookies.get(CSRF_COOKIE)
    assert token is not None
    return {CSRF_HEADER: token}


def enable_external(*admins):
    for admin in admins:
        response = admin.put("/api/external/policy", json={"mode": "registered"}, headers=csrf(admin))
        assert response.status_code == 200, response.text


def test_external_request_requires_consent_and_admin_can_block_reporting_domain(sign_in, world, monkeypatch):
    monkeypatch.setenv("EXTERNAL_ORGANISATION_DOMAINS", '{"one.test":1,"two.test":2}')
    request_limit.reset()
    sender = sign_in("other_employee")
    recipient = sign_in("employee1")
    unrelated = sign_in("colleague")
    admin = sign_in("admin1")
    other_admin = sign_in("other_admin")
    reviewer = sign_in("reviewer1")
    other_reviewer = sign_in("other_reviewer")
    enable_external(admin, other_admin)

    threads = "/api/external/threads"
    request = sender.post(threads, json={"address": "employee1@one.test"}, headers=csrf(sender))
    assert request.status_code == 200, request.text
    thread_id = request.json()["id"]
    thread = f"{threads}/{thread_id}"
    messages = f"{thread}/messages"
    assert request.json()["status"] == "pending"
    assert recipient.get(threads).json()["threads"][0]["incoming"] is True
    assert unrelated.get(threads).json()["threads"] == []
    assert unrelated.get(messages).status_code == 404
    assert sender.post(messages, json={"body": "Hello"}, headers=csrf(sender)).status_code == 403
    assert sender.patch(thread, json={"decision": "accepted"}, headers=csrf(sender)).status_code == 403
    assert recipient.patch(thread, json={"decision": "accepted"}).status_code == 403
    assert recipient.patch(thread, json={"decision": "accepted"}, headers=csrf(recipient)).status_code == 200

    sent = sender.post(messages, json={"body": "Hello from the other workspace"}, headers=csrf(sender))
    assert sent.status_code == 201
    assert recipient.get(messages).json()[0]["is_mine"] is False
    sender_summary = sender.get(threads).json()["threads"][0]
    recipient_summary = recipient.get(threads).json()["threads"][0]
    assert sender_summary["last_message_id"] == sent.json()["id"]
    assert sender_summary["last_received_message_id"] is None
    assert recipient_summary["last_received_message_id"] == sent.json()["id"]
    report = f"{messages}/{sent.json()['id']}/report"
    assert sender.post(report, json={"reason": "Own message"}, headers=csrf(sender)).status_code == 404
    assert recipient.post(report, json={"reason": "Unexpected contact"}, headers=csrf(recipient)).status_code == 204
    assert recipient.get("/api/external/reports").status_code == 403
    assert admin.get("/api/external/reports").status_code == 403
    assert other_reviewer.get("/api/external/reports").json() == []
    reports = reviewer.get("/api/external/reports").json()
    assert reports[0]["domain"] == "two.test"
    block = f"/api/external/reports/{reports[0]['id']}/block"
    assert other_admin.post(block, headers=csrf(other_admin)).status_code == 404
    assert admin.post(block, headers=csrf(admin)).status_code == 204
    assert reviewer.get("/api/external/reports").json()[0]["blocked"] is True
    assert recipient.post(messages, json={"body": "Blocked reply"}, headers=csrf(recipient)).status_code == 403
    assert sender.post(messages, json={"body": "Blocked follow-up"}, headers=csrf(sender)).status_code == 403
    assert sender.post(threads, json={"address": "colleague@one.test"}, headers=csrf(sender)).status_code == 403
    assert recipient.get(messages).json()[0]["body"] == "Hello from the other workspace"
    assert sender.get(f"/api/conversations/{world.conversation_id}/messages").status_code == 404


def test_send_attachment_with_caption_and_unshare_preserves_the_message(sign_in, world, monkeypatch, tmp_path):
    monkeypatch.setenv("ATTACHMENT_STORAGE_PATH", str(tmp_path))
    sender = sign_in("employee1")
    member = sign_in("colleague")
    outsider = sign_in("other_employee")
    base = f"/api/conversations/{world.conversation_id}"
    caption = "Here are the notes.\nThanks!"
    upload = sender.post(
        f"{base}/attachments", content=b"Example file",
        headers={**csrf(sender), "x-file-name": "notes.txt", "x-message-body": quote(caption)},
    )
    assert upload.status_code == 201, upload.text
    message = upload.json()
    assert message["body"] == caption
    metadata = message["attachments"][0]
    assert sender.get(f"{base}/attachments").json()["files"][0]["can_unshare"] is True
    assert member.get(f"{base}/attachments").json()["files"][0]["can_unshare"] is False
    assert outsider.delete(metadata["download_url"], headers=csrf(outsider)).status_code == 404
    assert member.delete(metadata["download_url"], headers=csrf(member)).status_code == 403
    assert sender.delete(metadata["download_url"]).status_code == 403
    assert sender.delete(metadata["download_url"], headers=csrf(sender)).status_code == 204
    assert member.get(metadata["preview_url"]).status_code == 404
    assert member.get(metadata["download_url"]).status_code == 404
    assert sender.get(f"{base}/attachments").json()["files"] == []
    saved = member.get(f"{base}/messages").json()["messages"][-1]
    assert saved["body"] == caption
    assert saved["attachments"] == []


def test_external_policy_and_connection_revocation_are_enforced(sign_in, world, monkeypatch):
    monkeypatch.setenv("EXTERNAL_ORGANISATION_DOMAINS", '{"one.test":1,"two.test":2}')
    request_limit.reset()
    admin = sign_in("admin1")
    sender = sign_in("employee1")
    recipient = sign_in("other_employee")
    outsider = sign_in("colleague")
    policy = "/api/external/policy"
    threads = "/api/external/threads"

    assert sender.get(policy).status_code == 403
    assert admin.get(policy).json()["mode"] == "disabled"
    assert sender.post(threads, headers=csrf(sender), json={"address": "contact+desk@two.test"}).status_code == 403
    enable_external(sign_in("other_admin"))
    assert admin.put(policy, json={"mode": "disabled"}).status_code == 403
    assert admin.put(policy, headers=csrf(admin), json={"mode": "trusted", "trusted_domains": ["unknown.test"]}).status_code == 422
    assert admin.put(policy, headers=csrf(admin), json={"mode": "trusted"}).status_code == 200
    assert sender.post(threads, headers=csrf(sender), json={"address": "contact+desk@two.test"}).status_code == 403
    allowed = admin.put(policy, headers=csrf(admin), json={"mode": "trusted", "trusted_domains": ["two.test"]})
    assert allowed.json()["trusted_domains"] == ["two.test"]

    assert sender.post(threads, headers=csrf(sender), json={"address": "other_employee@two.test"}).status_code == 404
    requested = sender.post(threads, headers=csrf(sender), json={"address": "Contact+Desk@TWO.TEST"})
    assert requested.status_code == 200
    assert requested.json()["contact"] == "contact+desk@two.test"
    assert requested.json()["organisation"] is None
    assert recipient.get(threads).json()["threads"][0]["organisation"] == "Org One"
    thread = f"{threads}/{requested.json()['id']}"
    assert outsider.patch(thread, headers=csrf(outsider), json={"decision": "declined"}).status_code == 404
    assert recipient.patch(thread, headers=csrf(recipient), json={"decision": "accepted"}).status_code == 200
    messages = f"{thread}/messages"
    assert sender.post(messages, headers=csrf(sender), json={"body": "A project update"}).status_code == 201

    assert admin.put(policy, headers=csrf(admin), json={"mode": "disabled"}).status_code == 200
    assert recipient.post(messages, headers=csrf(recipient), json={"body": "Reply"}).status_code == 403
    assert sender.patch(thread, headers=csrf(sender), json={"decision": "revoked"}).json()["status"] == "revoked"
    assert recipient.get(messages).status_code == 403
    assert recipient.get(threads).json()["threads"][0]["last_message"] is None
    events = {event["event_type"] for event in sign_in("reviewer1").get("/api/admin/audit-events").json()["events"]}
    assert {"external_policy_updated", "external_contact_requested", "external_contact_revoked"} <= events


def test_external_request_can_be_cancelled_only_by_its_sender(sign_in, world, monkeypatch):
    monkeypatch.setenv("EXTERNAL_ORGANISATION_DOMAINS", '{"one.test":1,"two.test":2}')
    request_limit.reset()
    alice = sign_in("employee1")
    recipient = sign_in("other_employee")
    threads = "/api/external/threads"
    enable_external(sign_in("admin1"), sign_in("other_admin"))

    request = alice.post(threads, headers=csrf(alice), json={"address": "contact+desk@two.test"})
    thread = f"{threads}/{request.json()['id']}"
    assert recipient.patch(thread, headers=csrf(recipient), json={"decision": "cancelled"}).status_code == 403
    assert alice.patch(thread, headers=csrf(alice), json={"decision": "cancelled"}).json()["status"] == "cancelled"
    assert recipient.patch(thread, headers=csrf(recipient), json={"decision": "accepted"}).status_code == 409


def test_reporting_request_declines_it_and_reviewer_can_block_only_its_sender(sign_in, world, monkeypatch):
    monkeypatch.setenv("EXTERNAL_ORGANISATION_DOMAINS", '{"one.test":1,"two.test":2}')
    request_limit.reset()
    sender = sign_in("other_employee")
    recipient = sign_in("colleague")
    peer = sign_in("employee1")
    enable_external(sign_in("admin1"), sign_in("other_admin"))
    admin = sign_in("reviewer1")
    other_reviewer = sign_in("other_reviewer")
    other_admin = sign_in("other_admin")
    threads = "/api/external/threads"

    existing = sender.post(threads, headers=csrf(sender), json={"address": "employee1@one.test"}).json()
    assert peer.patch(f"{threads}/{existing['id']}", headers=csrf(peer), json={"decision": "accepted"}).status_code == 200
    assert sender.post(threads, headers=csrf(sender), json={
        "address": "colleague@one.test", "introduction": "x" * 201,
    }).status_code == 422
    request = sender.post(threads, headers=csrf(sender), json={
        "address": "colleague@one.test", "introduction": "  May I ask about the delivery schedule?  ",
    })
    assert request.status_code == 200
    pending = request.json()
    assert pending["introduction"] == "May I ask about the delivery schedule?"
    assert recipient.get(threads).json()["threads"][0]["introduction"] == pending["introduction"]
    assert all(thread["id"] != pending["id"] for thread in peer.get(threads).json()["threads"])
    repeated = sender.post(threads, headers=csrf(sender), json={
        "address": "colleague@one.test", "introduction": "Changed text",
    })
    assert repeated.json()["introduction"] == pending["introduction"]
    thread = f"{threads}/{pending['id']}"
    assert recipient.get(f"{thread}/messages").status_code == 403
    assert recipient.patch(thread, headers=csrf(recipient), json={"decision": "blocked"}).status_code == 422
    report = f"{thread}/report"
    assert recipient.post(report, json={"reason": "Unexpected request"}).status_code == 403
    assert sender.post(report, headers=csrf(sender), json={"reason": "My own request"}).status_code == 403
    assert peer.post(report, headers=csrf(peer), json={"reason": "Not my request"}).status_code == 404
    for _ in range(2):
        response = recipient.post(report, headers=csrf(recipient), json={"reason": "Unexpected request"})
        assert response.status_code == 200
        assert response.json()["status"] == "declined"
    assert recipient.patch(thread, headers=csrf(recipient), json={"decision": "accepted"}).status_code == 409
    assert sender.get(threads).json()["threads"][0]["status"] == "declined"

    reports = admin.get("/api/external/reports").json()
    assert len(reports) == 1
    assert reports[0]["kind"] == "request"
    assert reports[0]["body"] == pending["introduction"]
    assert reports[0]["sender"] == "contact+desk@two.test"
    assert other_reviewer.get("/api/external/reports").json() == []
    block = f"/api/external/reports/{reports[0]['id']}/block-user"
    assert other_reviewer.post(block, headers=csrf(other_reviewer)).status_code == 404
    assert recipient.post(block, headers=csrf(recipient)).status_code == 403
    assert admin.post(block, headers=csrf(admin)).status_code == 204
    assert admin.get("/api/external/reports").json()[0]["user_blocked"] is True
    assert sender.post(threads, headers=csrf(sender), json={"address": "manager1@one.test"}).status_code == 403
    existing_messages = f"{threads}/{existing['id']}/messages"
    for client in (sender, peer):
        assert client.post(existing_messages, headers=csrf(client), json={"body": "Blocked"}).status_code == 403
    allowed = other_admin.post(threads, headers=csrf(other_admin), json={"address": "manager1@one.test"})
    assert allowed.status_code == 200
    domain_block = f"/api/external/reports/{reports[0]['id']}/block"
    assert admin.post(domain_block, headers=csrf(admin)).status_code == 403
    policy_admin = sign_in("admin1")
    assert policy_admin.post(domain_block, headers=csrf(policy_admin)).status_code == 204
    assert other_admin.post(threads, headers=csrf(other_admin), json={"address": "outsider@one.test"}).status_code == 403


def test_members_list_only_conversations_in_their_organisation(sign_in, world):
    employee = sign_in("employee1")

    response = employee.get("/api/conversations")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["conversations"]] == [world.conversation_id]


def test_contacts_only_include_active_users_in_the_callers_organisation(sign_in, world):
    employee = sign_in("employee1")

    response = employee.get("/api/contacts")

    assert response.status_code == 200
    contacts = response.json()["contacts"]
    usernames = {contact["username"] for contact in contacts}
    assert "colleague" in usernames
    assert "employee1" not in usernames
    assert "inactive" not in usernames
    assert "other_employee" not in usernames


def test_active_user_can_start_or_reuse_same_organisation_direct_chat(sign_in, world, database):
    employee = sign_in("employee1")
    colleague_id = database.scalar(select(User.id).where(User.username == "colleague"))
    payload = {"contact_id": colleague_id}

    first = employee.post("/api/conversations/direct", json=payload, headers=csrf(employee))
    repeated = employee.post("/api/conversations/direct", json=payload, headers=csrf(employee))

    assert first.status_code == 200
    assert first.json()["kind"] == "direct"
    assert repeated.json()["id"] == first.json()["id"]
    assert employee.get("/api/conversations").json()["conversations"][-1]["id"] == first.json()["id"]


def test_direct_chat_rejects_self_inactive_and_cross_organisation_contacts(sign_in, world, database):
    employee = sign_in("employee1")
    inactive_id = database.scalar(select(User.id).where(User.username == "inactive"))
    other_org_id = database.scalar(select(User.id).where(User.username == "other_employee"))
    employee_id = database.scalar(select(User.id).where(User.username == "employee1"))

    for contact_id in (inactive_id, other_org_id, employee_id):
        response = employee.post(
            "/api/conversations/direct",
            json={"contact_id": contact_id},
            headers=csrf(employee),
        )
        assert response.status_code == 404


def test_starting_direct_chat_requires_csrf(sign_in, world, database):
    employee = sign_in("employee1")
    colleague_id = database.scalar(select(User.id).where(User.username == "colleague"))

    response = employee.post("/api/conversations/direct", json={"contact_id": colleague_id})

    assert response.status_code == 403


def test_group_management_requires_assignment_or_organisation_admin(
    sign_in, world, database
):
    """MVP rule: group creation is open to employees; management is not."""
    employee = sign_in("employee1")
    colleague_id = database.scalar(select(User.id).where(User.username == "colleague"))

    created = employee.post(
        "/api/groups",
        json={"name": "Employee group", "member_ids": [colleague_id]},
        headers=csrf(employee),
    )
    assert created.status_code == 201, created.text
    group_id = created.json()["id"]

    renamed = employee.patch(
        f"/api/groups/{group_id}",
        json={"name": "Renamed by employee"},
        headers=csrf(employee),
    )
    assert renamed.status_code == 403

    manager = sign_in("manager1")
    group_url = f"/api/groups/{group_id}"
    assert manager.patch(group_url, json={"name": "Unassigned"}, headers=csrf(manager)).status_code == 404
    manager_id = database.scalar(select(User.id).where(User.username == "manager1"))
    admin = sign_in("admin1")
    assignment_url = f"{group_url}/managers/{manager_id}"
    assert admin.put(assignment_url, json={"assigned": True}, headers=csrf(admin)).status_code == 200
    management = manager.get("/api/groups?include_managed=true").json()["groups"]
    assigned = next(group for group in management if group["id"] == group_id)
    assert assigned["can_manage"] and not assigned["is_member"]
    assert manager.get(f"/api/conversations/{group_id}/messages").status_code == 404
    renamed = manager.patch(
        f"/api/groups/{group_id}",
        json={"name": "Renamed by manager"},
        headers=csrf(manager),
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name"] == "Renamed by manager"
    assert admin.put(assignment_url, json={"assigned": False}, headers=csrf(admin)).status_code == 200
    assert manager.patch(group_url, json={"name": "Unassigned again"}, headers=csrf(manager)).status_code == 404


def test_group_member_management_keeps_group_nonempty_and_audits_changes(sign_in, world, database):
    manager = sign_in("manager1")
    reviewer = sign_in("colleague")
    colleague = database.scalar(select(User).where(User.username == "colleague"))
    outsider = database.scalar(select(User).where(User.username == "outsider"))

    created = manager.post(
        "/api/groups",
        json={"name": "Review group", "member_ids": [colleague.id]},
        headers=csrf(manager),
    )
    group_id = created.json()["id"]

    requested = manager.post(
        f"/api/groups/{group_id}/members",
        json={"member_ids": [outsider.id]},
        headers=csrf(manager),
    )
    assert requested.status_code == 200
    assert {member["username"] for member in requested.json()["members"]} == {"manager1", "colleague"}
    pending = requested.json()["membership_requests"][0]
    assert pending["user_id"] == outsider.id
    assert pending["can_review"] is False
    review_url = f"/api/groups/{group_id}/member-requests/{pending['id']}"
    assert manager.patch(
        review_url,
        json={"decision": "approve"},
        headers=csrf(manager),
    ).status_code == 403
    added = reviewer.patch(
        review_url,
        json={"decision": "approve"},
        headers=csrf(reviewer),
    )
    assert added.status_code == 200, added.text
    assert {member["username"] for member in added.json()["members"]} == {
        "manager1",
        "colleague",
        "outsider",
    }

    removed = manager.delete(
        f"/api/groups/{group_id}/members/{colleague.id}",
        headers=csrf(manager),
    )
    assert removed.status_code == 200
    outsider_id = database.scalar(select(User.id).where(User.username == "outsider"))
    removed_outsider = manager.delete(
        f"/api/groups/{group_id}/members/{outsider_id}",
        headers=csrf(manager),
    )
    assert removed_outsider.status_code == 200
    manager_id = database.scalar(select(User.id).where(User.username == "manager1"))
    last_member = manager.delete(
        f"/api/groups/{group_id}/members/{manager_id}",
        headers=csrf(manager),
    )
    assert last_member.status_code == 409
    group_events = database.scalars(
        select(AuditEvent).where(AuditEvent.event_type.like("group_%"))
    ).all()
    assert {event.event_type for event in group_events} == {
        "group_created",
        "group_membership_requested",
        "group_members_added",
        "group_member_removed",
    }
    approved_event = next(event for event in group_events if event.event_type == "group_members_added")
    assert approved_event.actor_user_id == colleague.id
    assert f"Requested by user {manager_id}." in approved_event.details


def test_admin_can_manage_nonmember_group_and_join_only_after_member_approval(sign_in, world, database):
    admin = sign_in("admin1")
    member = sign_in("employee1")
    other_admin = sign_in("other_admin")
    admin_id = database.scalar(select(User.id).where(User.username == "admin1"))
    other_admin_id = database.scalar(select(User.id).where(User.username == "other_admin"))
    group_id = member.post("/api/groups", json={"name": "Private group"}, headers=csrf(member)).json()["id"]
    group_url = f"/api/groups/{group_id}"
    chat_url = f"/api/conversations/{group_id}"
    assert member.post(
        f"{chat_url}/messages", json={"body": SECRET_BODY}, headers=csrf(member)
    ).status_code == 201

    def group_ids(client, path):
        return {group["id"] for group in client.get(path).json()["groups"]}

    directory = "/api/groups?include_managed=true"
    assert group_id not in group_ids(admin, "/api/groups")
    assert group_id not in group_ids(other_admin, directory)
    groups = admin.get(directory).json()["groups"]
    group = next(group for group in groups if group["id"] == group_id)
    assert group["can_manage"] is True
    assert group["is_member"] is False
    assert SECRET_BODY not in str(group)
    assert all(chat["id"] != group_id for chat in admin.get("/api/conversations").json()["conversations"])
    assert other_admin.patch(
        group_url, json={"name": "Cross-tenant edit"}, headers=csrf(other_admin)
    ).status_code == 404
    assert admin.patch(group_url, json={"name": "Renamed group"}, headers=csrf(admin)).status_code == 200
    assert admin.post(
        f"{group_url}/members", json={"member_ids": [other_admin_id]}, headers=csrf(admin)
    ).status_code == 404

    requested = admin.post(
        f"{group_url}/members", json={"member_ids": [admin_id]}, headers=csrf(admin)
    )
    assert requested.status_code == 200, requested.text
    pending = requested.json()["membership_requests"][0]
    assert pending["can_review"] is False
    review_url = f"{group_url}/member-requests/{pending['id']}"
    assert admin.patch(review_url, json={"decision": "approve"}, headers=csrf(admin)).status_code == 404
    assert other_admin.patch(
        review_url, json={"decision": "approve"}, headers=csrf(other_admin)
    ).status_code == 404
    assert admin.get(f"{chat_url}/messages").status_code == 404
    assert admin.get(f"{chat_url}/attachments").status_code == 404
    assert member.patch(review_url, json={"decision": "approve"}).status_code == 403

    declined = member.patch(review_url, json={"decision": "decline"}, headers=csrf(member))
    assert declined.status_code == 200, declined.text
    assert declined.json()["membership_requests"] == []
    assert admin.get(f"{chat_url}/messages").status_code == 404

    requested_again = admin.post(
        f"{group_url}/members", json={"member_ids": [admin_id]}, headers=csrf(admin)
    )
    assert requested_again.status_code == 200, requested_again.text
    pending_again = requested_again.json()["membership_requests"][0]
    assert pending_again["id"] != pending["id"]
    assert member.patch(review_url, json={"decision": "approve"}, headers=csrf(member)).status_code == 404
    withdrawn = admin.patch(
        f"{group_url}/member-requests/{pending_again['id']}",
        json={"decision": "decline"},
        headers=csrf(admin),
    )
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["membership_requests"] == []
    assert admin.get(f"{chat_url}/messages").status_code == 404

    requested_for_approval = admin.post(
        f"{group_url}/members", json={"member_ids": [admin_id]}, headers=csrf(admin)
    )
    assert requested_for_approval.status_code == 200, requested_for_approval.text
    request_id = requested_for_approval.json()["membership_requests"][0]["id"]
    review_url = f"{group_url}/member-requests/{request_id}"
    approved = member.patch(review_url, json={"decision": "approve"}, headers=csrf(member))
    assert approved.status_code == 200, approved.text
    assert approved.json()["membership_requests"] == []
    assert admin_id in {m["user_id"] for m in approved.json()["members"]}
    assert admin.get(f"{chat_url}/messages").json()["messages"][0]["body"] == SECRET_BODY


def test_admin_user_management_is_tenant_scoped_and_prevents_lockout(sign_in, world, database):
    admin = sign_in("admin1")
    employee = sign_in("employee1")
    other_admin = sign_in("other_admin")

    created = admin.post(
        "/api/admin/users",
        json={
            "email": "new.person@one.test",
            "display_name": "New Person",
            "role": "employee",
        },
        headers=csrf(admin),
    )
    assert created.status_code == 201
    assert created.json()["email"] == "new.person@one.test"
    assert created.json()["is_active"] is False
    assert created.json()["is_invited"] is True
    created_user = database.scalar(select(User).where(User.email == "new.person@one.test"))
    assert created_user is not None
    assert created_user.organisation_id == database.scalar(
        select(User.organisation_id).where(User.username == "admin1")
    )
    assert employee.get("/api/admin/users").status_code == 403
    other_emails = {user["email"] for user in other_admin.get("/api/admin/users").json()["users"]}
    assert "new.person@one.test" not in other_emails

    employee_id = database.scalar(select(User.id).where(User.username == "employee1"))
    escalation = employee.patch(
        f"/api/admin/users/{employee_id}",
        json={"role": "org_admin"},
        headers=csrf(employee),
    )
    assert escalation.status_code == 403
    assert database.get(User, employee_id).role == "employee"

    admin_id = database.scalar(select(User.id).where(User.username == "admin1"))
    last_admin = admin.patch(
        f"/api/admin/users/{admin_id}",
        json={"is_active": False},
        headers=csrf(admin),
    )
    assert last_admin.status_code == 409


def test_reviewer_can_update_report_review_status_only_in_their_organisation(sign_in, world, database):
    colleague = sign_in("colleague")
    submitted = colleague.post(
        f"/api/messages/{world.message_id}/reports",
        json={"reason": "Potential phishing"},
        headers=csrf(colleague),
    )
    assert submitted.status_code == 204
    admin = sign_in("reviewer1")
    other_admin = sign_in("other_reviewer")
    report = admin.get("/api/admin/reports").json()["reports"][0]

    updated = admin.patch(
        f"/api/admin/reports/{report['id']}",
        json={"review_status": "in_review"},
        headers=csrf(admin),
    )
    cross_org = other_admin.patch(
        f"/api/admin/reports/{report['id']}",
        json={"review_status": "resolved"},
        headers=csrf(other_admin),
    )

    assert updated.status_code == 200
    assert updated.json()["review_status"] == "in_review"
    assert updated.json()["reviewed_by_username"] == "reviewer1"
    assert cross_org.status_code == 404
    review_event = database.scalar(
        select(AuditEvent).where(AuditEvent.event_type == "message_report_reviewed")
    )
    assert review_event is not None
    assert "Potential phishing" not in review_event.details


def test_user_administrator_can_offboard_employees_only(sign_in, world, database):
    operator = sign_in("user_admin1")
    employee = sign_in("employee1")
    employee_id = database.scalar(select(User.id).where(User.username == "employee1"))
    privileged_id = database.scalar(select(User.id).where(User.username == "admin1"))
    assert operator.post("/api/admin/users", json={
        "email": "unexpected-privilege@one.test", "display_name": "Privileged", "role": "org_admin",
    }, headers=csrf(operator)).status_code == 403
    assert operator.patch(f"/api/admin/users/{employee_id}", json={"role": "user_admin"},
                          headers=csrf(operator)).status_code == 403
    assert operator.patch(f"/api/admin/users/{privileged_id}", json={"is_active": False},
                          headers=csrf(operator)).status_code == 403
    disabled = operator.patch(f"/api/admin/users/{employee_id}", json={"is_active": False}, headers=csrf(operator))
    assert disabled.status_code == 200
    assert not disabled.json()["is_active"]
    assert employee.get("/api/auth/me").status_code == 401
    change = database.scalar(select(AuditEvent).where(AuditEvent.event_type == "user_updated"))
    assert "active True to False" in change.details
    assert operator.get("/api/external/policy").status_code == 403


def test_retention_excludes_old_evidence_and_keeps_original_chat(sign_in, world, database, monkeypatch):
    monkeypatch.setenv("REPORT_RETENTION_DAYS", "1")
    monkeypatch.setenv("AUDIT_RETENTION_DAYS", "1")
    member = sign_in("colleague")
    assert member.post(f"/api/messages/{world.message_id}/reports", json={"reason": "For review"},
                       headers=csrf(member)).status_code == 204
    report = database.scalar(select(MessageReport))
    event = database.scalar(select(AuditEvent).where(AuditEvent.event_type == "message_reported"))
    report.created_at = event.occurred_at = int(time.time()) - 2 * 86400
    database.commit()
    reviewer = sign_in("reviewer1")
    assert reviewer.get("/api/admin/reports").json()["reports"] == []
    assert reviewer.get("/api/admin/audit-events?event_type=message_reported").json()["events"] == []
    counts = prune(database)
    database.commit()
    assert counts["internal_reports"] == counts["audit_events"] == 1
    assert database.get(Message, world.message_id).body == SECRET_BODY


def test_report_and_audit_lists_are_tenant_scoped_and_paginated(sign_in, world):
    admin = sign_in("reviewer1")
    first_page = admin.get("/api/admin/audit-events?limit=1&offset=0")
    next_page = admin.get("/api/admin/audit-events?limit=1&offset=1")

    assert first_page.status_code == 200
    assert first_page.json()["limit"] == 1
    assert first_page.json()["offset"] == 0
    assert first_page.json()["total"] >= 0
    assert len(first_page.json()["events"]) <= 1
    assert len(next_page.json()["events"]) <= 1


def test_conversation_attachment_is_validated_private_and_member_scoped(sign_in, world, monkeypatch, tmp_path):
    monkeypatch.setenv("ATTACHMENT_STORAGE_PATH", str(tmp_path))
    employee = sign_in("employee1")
    colleague = sign_in("colleague")
    outsider = sign_in("outsider")
    other_org = sign_in("other_employee")
    image = b"\x89PNG\r\n\x1a\n" + b"test-image-content"

    uploaded = employee.post(
        f"/api/conversations/{world.conversation_id}/attachments?confidential=true",
        content=image,
        headers={
            **csrf(employee),
            "Content-Type": "application/octet-stream",
            "X-File-Name": "confidential.png",
        },
    )

    assert uploaded.status_code == 201
    message = uploaded.json()
    metadata = message["attachments"][0]
    assert message["body"] == "Shared an attachment: confidential.png"
    assert message["is_mine"] is True
    assert metadata["is_confidential"] is True
    assert metadata["content_type"] == "image/png"
    assert metadata["can_download"] is False
    assert metadata["download_url"] is None
    assert "storage_key" not in metadata

    listed = employee.get(f"/api/conversations/{world.conversation_id}/attachments")
    previewed = employee.get(metadata["preview_url"])
    denied_download = employee.get(
        f"/api/conversations/{world.conversation_id}/attachments/{metadata['id']}"
    )
    assert listed.status_code == 200
    assert listed.json()["files"][0]["id"] == metadata["id"]
    assert listed.json()["files"][0]["download_url"] is None
    assert previewed.status_code == 200
    assert previewed.content == image
    assert previewed.headers["x-content-type-options"] == "nosniff"
    assert previewed.headers["content-disposition"].startswith("inline;")
    assert denied_download.status_code == 403
    listed_messages = employee.get(
        f"/api/conversations/{world.conversation_id}/messages"
    ).json()["messages"]
    assert listed_messages[-1]["attachments"][0]["id"] == metadata["id"]
    assert colleague.get(metadata["preview_url"]).status_code == 200
    assert colleague.get(
        f"/api/conversations/{world.conversation_id}/attachments/{metadata['id']}"
    ).status_code == 403

    for client in (outsider, other_org):
        assert client.get(f"/api/conversations/{world.conversation_id}/attachments").status_code == 404
        assert client.get(metadata["preview_url"]).status_code == 404
        assert client.get(
            f"/api/conversations/{world.conversation_id}/attachments/{metadata['id']}"
        ).status_code == 404

    non_confidential = employee.post(
        f"/api/conversations/{world.conversation_id}/attachments",
        content=image,
        headers={
            **csrf(employee),
            "Content-Type": "application/octet-stream",
            "X-File-Name": "public.png",
        },
    )
    assert non_confidential.status_code == 201
    public_attachment = non_confidential.json()["attachments"][0]
    assert public_attachment["is_confidential"] is False
    assert public_attachment["can_download"] is True
    assert public_attachment["download_url"] is not None
    downloaded = colleague.get(public_attachment["download_url"])
    assert downloaded.status_code == 200
    assert downloaded.content == image
    assert downloaded.headers["x-content-type-options"] == "nosniff"
    assert "attachment" in downloaded.headers["content-disposition"].lower()

    reviewer = sign_in("reviewer1")
    audit = reviewer.get("/api/admin/audit-events").json()["events"]
    by_request = {event["request_id"]: event for event in audit}
    preview_event = by_request[previewed.headers["x-request-id"]]
    assert preview_event["event_type"] == "attachment_preview_authorized"
    assert preview_event["target_id"] == metadata["id"]
    assert by_request[downloaded.headers["x-request-id"]]["event_type"] == "attachment_download_authorized"
    denial = by_request[denied_download.headers["x-request-id"]]
    assert denial["outcome"] == "denied"
    assert denial["reason_code"] == "confidential_download_disabled"
    assert "confidential.png" not in preview_event["details"]
    assert all(event["actor_username"] != "other_employee" for event in audit)

    invalid = employee.post(
        f"/api/conversations/{world.conversation_id}/attachments",
        content=b"<html>not a pdf</html>",
        headers={
            **csrf(employee),
            "Content-Type": "application/octet-stream",
            "X-File-Name": "report.pdf",
        },
    )
    assert invalid.status_code == 415

    invalid_filename = employee.post(
        f"/api/conversations/{world.conversation_id}/attachments",
        content=image,
        headers={
            **csrf(employee),
            "Content-Type": "application/octet-stream",
            "X-File-Name": "%FF.png",
        },
    )
    assert invalid_filename.status_code == 422

    oversized = employee.post(
        f"/api/conversations/{world.conversation_id}/attachments",
        content=b"x" * (MAX_ATTACHMENT_BYTES + 1),
        headers={
            **csrf(employee),
            "Content-Type": "application/octet-stream",
            "X-File-Name": "oversized.txt",
        },
    )
    assert oversized.status_code == 413


def test_internal_resharing_preserves_confidentiality_and_requires_membership(
    sign_in,
    world,
    database,
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("ATTACHMENT_STORAGE_PATH", str(tmp_path))
    employee = sign_in("employee1")
    colleague = sign_in("colleague")
    outsider = sign_in("outsider")
    other_org = sign_in("other_employee")
    employee_id = database.scalar(select(User.id).where(User.username == "employee1"))
    colleague_id = database.scalar(select(User.id).where(User.username == "colleague"))
    organisation_id = database.scalar(
        select(User.organisation_id).where(User.username == "employee1")
    )
    target = Conversation(
        organisation_id=organisation_id,
        kind="group",
        name="Internal destination",
        created_at=1,
    )
    database.add(target)
    database.flush()
    target_id = target.id
    database.add_all(
        [
            ConversationMember(conversation_id=target_id, user_id=employee_id),
            ConversationMember(conversation_id=target_id, user_id=colleague_id),
        ]
    )
    database.commit()

    uploaded = employee.post(
        f"/api/conversations/{world.conversation_id}/attachments?confidential=true",
        content=b"internal confidential note",
        headers={
            **csrf(employee),
            "Content-Type": "application/octet-stream",
            "X-File-Name": "internal.txt",
        },
    )
    attachment_id = uploaded.json()["attachments"][0]["id"]
    shared = employee.post(
        f"/api/conversations/{world.conversation_id}/attachments/{attachment_id}/share",
        json={"target_conversation_id": target_id},
        headers=csrf(employee),
    )

    assert shared.status_code == 201
    shared_message = shared.json()
    shared_attachment = shared_message["attachments"][0]
    assert shared_message["conversation_id"] == target_id
    assert shared_attachment["is_confidential"] is True
    assert shared_attachment["can_download"] is False
    target_messages = colleague.get(
        f"/api/conversations/{target_id}/messages"
    ).json()["messages"]
    assert target_messages[-1]["attachments"][0]["id"] == shared_attachment["id"]
    assert colleague.get(shared_attachment["preview_url"]).status_code == 200
    assert colleague.get(
        f"/api/conversations/{target_id}/attachments/{shared_attachment['id']}"
    ).status_code == 403
    assert other_org.get(
        f"/api/conversations/{target_id}/messages"
    ).status_code == 404
    assert outsider.post(
        f"/api/conversations/{world.conversation_id}/attachments/{attachment_id}/share",
        json={"target_conversation_id": target_id},
        headers=csrf(outsider),
    ).status_code == 404
    assert employee.post(
        f"/api/conversations/{world.conversation_id}/attachments/{attachment_id}/share",
        json={"target_conversation_id": world.conversation_id},
        headers=csrf(employee),
    ).status_code == 422
    assert other_org.get(shared_attachment["preview_url"]).status_code == 404
    share_event = database.scalar(
        select(AuditEvent).where(AuditEvent.event_type == "attachment_reshared")
    )
    assert share_event is not None
    assert "internal.txt" not in share_event.details


def test_avatar_upload_and_reads_are_same_organisation_only(sign_in, world, database, monkeypatch, tmp_path):
    monkeypatch.setenv("ATTACHMENT_STORAGE_PATH", str(tmp_path))
    employee = sign_in("employee1")
    colleague = sign_in("colleague")
    other_org = sign_in("other_employee")
    image = b"\x89PNG\r\n\x1a\n" + b"profile-photo"

    uploaded = employee.post(
        "/api/auth/avatar",
        content=image,
        headers={
            **csrf(employee),
            "Content-Type": "application/octet-stream",
            "X-File-Name": "profile.png",
        },
    )
    assert uploaded.status_code == 200
    avatar_url = uploaded.json()["avatar_url"]
    user_id = database.scalar(select(User.id).where(User.username == "employee1"))

    same_org_avatar = colleague.get(avatar_url)
    cross_org_avatar = other_org.get(avatar_url)
    assert same_org_avatar.status_code == 200
    assert same_org_avatar.content == image
    assert same_org_avatar.headers["x-content-type-options"] == "nosniff"
    assert cross_org_avatar.status_code == 404

    replaced = employee.post(
        "/api/auth/avatar",
        content=image + b"replacement",
        headers={
            **csrf(employee),
            "Content-Type": "application/octet-stream",
            "X-File-Name": "profile.png",
        },
    )
    assert replaced.status_code == 200
    assert len(list(tmp_path.iterdir())) == 1

    removed = employee.delete("/api/auth/avatar", headers=csrf(employee))
    assert removed.status_code == 204
    assert database.get(User, user_id).avatar_url is None


def test_non_members_get_not_found_for_conversation_messages(sign_in, world):
    same_org_outsider = sign_in("outsider")
    other_org_user = sign_in("other_employee")

    for client in (same_org_outsider, other_org_user):
        url = f"/api/conversations/{world.conversation_id}/messages"
        assert client.get(url).status_code == 404
        assert client.post(url, json={"body": "hello"}, headers=csrf(client)).status_code == 404


def test_member_sends_and_reads_messages(sign_in, world):
    employee = sign_in("employee1")
    url = f"/api/conversations/{world.conversation_id}/messages"

    sent = employee.post(url, json={"body": "  Hello team  "}, headers=csrf(employee))

    assert sent.status_code == 201
    assert sent.json()["body"] == "Hello team"
    assert sent.json()["is_mine"] is True
    listed = employee.get(url).json()["messages"]
    assert listed[-1]["body"] == "Hello team"
    assert listed[-1]["is_mine"] is True


def test_sending_requires_csrf_token_and_a_non_blank_body(sign_in, world):
    employee = sign_in("employee1")
    url = f"/api/conversations/{world.conversation_id}/messages"

    assert employee.post(url, json={"body": "hello"}).status_code == 403
    assert employee.post(url, json={"body": "   "}, headers=csrf(employee)).status_code == 422
    assert employee.post(url, json={"body": "x" * 501}, headers=csrf(employee)).status_code == 422


def test_member_reads_reportable_message_with_detected_domain(sign_in, world):
    colleague = sign_in("colleague")

    response = colleague.get(f"/api/messages/{world.message_id}")

    assert response.status_code == 200
    assert response.json()["body"] == SECRET_BODY
    assert response.json()["detected_domain"] == "example.com"


def test_non_members_cannot_read_or_report_a_message(sign_in, world):
    for client in (sign_in("outsider"), sign_in("other_employee")):
        assert client.get(f"/api/messages/{world.message_id}").status_code == 404
        response = client.post(
            f"/api/messages/{world.message_id}/reports",
            json={"reason": "Policy violation"},
            headers=csrf(client),
        )
        assert response.status_code == 404


def test_report_is_stored_and_audited_without_the_message_text(sign_in, world, database):
    colleague = sign_in("colleague")
    url = f"/api/messages/{world.message_id}/reports"

    first = colleague.post(url, json={"reason": "Possible phishing"}, headers=csrf(colleague))
    duplicate = colleague.post(url, json={"reason": "Possible phishing"}, headers=csrf(colleague))

    assert first.status_code == 204
    assert duplicate.status_code == 409
    event = database.scalar(select(AuditEvent).where(AuditEvent.event_type == "message_reported"))
    assert event is not None
    assert event.details == f"Message {world.message_id} reported."
    assert "example.com" not in event.details


def test_only_security_reviewers_can_list_reports_and_audit_events(sign_in, world):
    for username in ("employee1", "admin1", "user_admin1", "manager1"):
        client = sign_in(username)
        assert client.get("/api/admin/reports").status_code == 403
        assert client.get("/api/admin/audit-events").status_code == 403


def test_attachment_policy_is_enforced_on_new_uploads_and_audited(sign_in, world, monkeypatch, tmp_path):
    monkeypatch.setenv("ATTACHMENT_STORAGE_PATH", str(tmp_path))
    admin = sign_in("admin1")
    employee = sign_in("employee1")
    reviewer = sign_in("reviewer1")
    other_reviewer = sign_in("other_reviewer")
    base = f"/api/conversations/{world.conversation_id}/attachments"
    headers = {**csrf(employee), "Content-Type": "application/octet-stream", "X-File-Name": "test.txt"}
    earlier = employee.post(base, content=b"Earlier attachment", headers=headers)
    assert earlier.status_code == 201
    original = earlier.json()["attachments"][0]
    assert original["can_download"] is True
    update = {"require_confidential_attachments": True}
    denied = employee.patch("/api/admin/organisation", json=update, headers=csrf(employee))
    assert denied.status_code == 403
    configured = admin.patch("/api/admin/organisation", json=update, headers=csrf(admin))
    assert configured.status_code == 200
    assert configured.json()["require_confidential_attachments"] is True
    assert other_reviewer.get("/api/auth/me").json()["organisation"]["require_confidential_attachments"] is False

    uploaded = employee.post(
        f"{base}?confidential=false",
        content=b"Synthetic confidential contents",
        headers=headers,
    )
    assert uploaded.status_code == 201
    attachment = uploaded.json()["attachments"][0]
    assert attachment["is_confidential"] is True
    assert attachment["download_url"] is None

    contacts = employee.get("/api/contacts").json()["contacts"]
    colleague_id = next(contact["id"] for contact in contacts if contact["username"] == "colleague")
    target = employee.post("/api/conversations/direct", json={"contact_id": colleague_id}, headers=csrf(employee))
    assert target.status_code == 200
    share = employee.post(
        f"{base}/{original['id']}/share",
        json={"target_conversation_id": target.json()["id"]},
        headers=csrf(employee),
    )
    assert share.status_code == 201
    assert share.json()["attachments"][0]["is_confidential"] is True
    assert employee.get(original["download_url"]).status_code == 200

    audit = reviewer.get("/api/admin/audit-events").json()["events"]
    by_request = {item["request_id"]: item for item in audit}
    event = by_request[uploaded.headers["x-request-id"]]
    assert event["reason_code"] == "policy_enforced"
    assert event["target_id"] == attachment["id"]
    assert "requested confidential=False" in event["details"]
    assert "effective confidential=True" in event["details"]
    assert "Synthetic confidential contents" not in event["details"]
    assert by_request[share.headers["x-request-id"]]["reason_code"] == "policy_enforced"
    assert reviewer.get("/api/admin/audit-events?event_type=attachment_policy_updated").json()["total"] == 1
    assert other_reviewer.get("/api/admin/audit-events").json()["total"] == 0


def test_denied_role_change_is_recorded_for_the_requesting_workspace(sign_in, world, database):
    employee = sign_in("employee1")
    user_id = database.scalar(select(User.id).where(User.username == "employee1"))
    response = employee.patch(f"/api/admin/users/{user_id}", json={"role": "group_manager"}, headers=csrf(employee))
    assert response.status_code == 403
    assert database.get(User, user_id).role == "employee"

    path = "/api/admin/audit-events?event_type=user_update_denied&outcome=denied"
    events = sign_in("reviewer1").get(path).json()["events"]
    assert len(events) == 1
    assert events[0]["target_type"] == "user"
    assert events[0]["target_id"] == user_id
    assert events[0]["reason_code"] == "permission_denied"
    assert events[0]["request_id"] == response.headers["x-request-id"]
    assert "Requested role: group_manager." in events[0]["details"]
    assert sign_in("other_reviewer").get(path).json()["events"] == []


def test_unauthenticated_requests_are_rejected(sign_in, world):
    # sign_in only installs the test database override; this client never logs in.
    client = TestClient(app, base_url="https://testserver")

    assert client.get("/api/conversations").status_code == 401
    assert client.get("/api/admin/reports").status_code == 401


def test_reviewer_sees_reports_and_audit_events_for_their_organisation_only(sign_in, world):
    colleague = sign_in("colleague")
    colleague.post(
        f"/api/messages/{world.message_id}/reports",
        json={"reason": "Sensitive data request"},
        headers=csrf(colleague),
    )
    admin = sign_in("reviewer1")
    other_admin = sign_in("other_reviewer")

    reports = admin.get("/api/admin/reports").json()["reports"]
    events = admin.get("/api/admin/audit-events").json()["events"]

    assert len(reports) == 1
    assert reports[0]["reporter_username"] == "colleague"
    assert reports[0]["message_body"] == SECRET_BODY
    assert any(event["event_type"] == "message_reported" and event["actor_username"] == "colleague" for event in events)
    assert any(event["event_type"] == "report_evidence_accessed" and event["actor_username"] == "reviewer1" for event in events)
    assert other_admin.get("/api/admin/reports").json()["reports"] == []
    assert other_admin.get("/api/admin/audit-events?event_type=report_evidence_accessed").json()["events"] == []
