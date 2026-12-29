"""MVP chat tests: conversations, groups, REST send and WebSocket delivery."""

import uuid
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from starlette.websockets import WebSocketDisconnect

from app.database import get_db
from app.main import app
from app.models.base import Base
from app.models.conversation import Conversation, ConversationMember
from app.models.message import Message
from app.models.organisation import Organisation
from app.models.user import User
from app.services.auth import (
    CSRF_COOKIE,
    CSRF_HEADER,
    SESSION_COOKIE,
    hash_password,
    login_rate_limiter,
    token_hash,
)
from app.models.auth_session import AuthSession
from app.models.audit_event import AuditEvent

# Generated per run so no credential is hard-coded in the test suite.
PASSWORD = uuid.uuid4().hex
PASSWORD_HASH = hash_password(PASSWORD)


@dataclass(frozen=True)
class World:
    conversation_id: int
    message_id: int
    employee_id: int
    colleague_id: int
    outsider_id: int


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


def _user(username: str, role: str, organisation_id: int) -> User:
    return User(
        username=username,
        email=f"{username}@sample.test",
        display_name=username.title(),
        password_hash=PASSWORD_HASH,
        role=role,
        organisation_id=organisation_id,
        avatar_url=None,
        is_active=True,
    )


@pytest.fixture
def world(database) -> World:
    org = Organisation(name="Org One")
    other_org = Organisation(name="Org Two")
    database.add_all([org, other_org])
    database.flush()
    employee = _user("employee1", "employee", org.id)
    colleague = _user("colleague", "employee", org.id)
    outsider = _user("outsider", "employee", org.id)
    admin = _user("admin1", "org_admin", org.id)
    reviewer = _user("reviewer1", "security_reviewer", org.id)
    database.add_all([employee, colleague, outsider, admin, reviewer])
    database.flush()
    conversation = Conversation(
        organisation_id=org.id, kind="group", name="Team", created_at=0
    )
    database.add(conversation)
    database.flush()
    database.add_all(
        [
            ConversationMember(conversation_id=conversation.id, user_id=employee.id),
            ConversationMember(conversation_id=conversation.id, user_id=colleague.id),
            ConversationMember(conversation_id=conversation.id, user_id=admin.id),
        ]
    )
    message = Message(
        conversation_id=conversation.id,
        sender_id=colleague.id,
        body="First message",
        created_at=0,
    )
    database.add(message)
    database.commit()
    return World(
        conversation_id=conversation.id,
        message_id=message.id,
        employee_id=employee.id,
        colleague_id=colleague.id,
        outsider_id=outsider.id,
    )


def ws_connect(client: TestClient):
    """Open the chat socket with the session cookie, as the browser would.

    TestClient does not send Secure cookies over its ws:// test transport,
    so the cookie header is passed explicitly.
    """
    token = client.cookies.get(SESSION_COOKIE)
    assert token is not None
    return client.websocket_connect(
        "/api/ws/chat", headers={"cookie": f"{SESSION_COOKIE}={token}"}
    )


def csrf(client: TestClient) -> dict[str, str]:
    token = client.cookies.get(CSRF_COOKIE)
    assert token is not None
    return {CSRF_HEADER: token}


@pytest.fixture
def sign_in(database, signed_in_client):
    def override_db():
        yield database

    app.dependency_overrides[get_db] = override_db

    def _sign_in(username: str) -> TestClient:
        user = database.scalar(select(User).where(User.username == username))
        return signed_in_client(app, database, user)

    yield _sign_in
    app.dependency_overrides.clear()


def test_conversation_list_includes_last_message_and_member_count(sign_in, world):
    employee = sign_in("employee1")
    response = employee.get("/api/conversations")
    assert response.status_code == 200
    conversations = response.json()["conversations"]
    assert len(conversations) == 1
    assert conversations[0]["id"] == world.conversation_id
    assert conversations[0]["last_message"] == "First message"
    assert conversations[0]["last_message_at"] is not None
    assert conversations[0]["last_message_id"] == world.message_id
    assert conversations[0]["last_received_message_id"] == world.message_id
    assert conversations[0]["member_count"] == 3


def test_starting_a_direct_chat_is_idempotent(sign_in, world):
    employee = sign_in("employee1")
    payload = {"contact_id": world.colleague_id}
    first = employee.post("/api/conversations/direct", json=payload, headers=csrf(employee))
    second = employee.post("/api/conversations/direct", json=payload, headers=csrf(employee))
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["kind"] == "direct"
    assert first.json()["member_count"] == 2


def test_regular_employee_can_create_a_group(sign_in, world):
    employee = sign_in("employee1")
    response = employee.post(
        "/api/groups",
        json={"name": "Study group", "member_ids": [world.colleague_id]},
        headers=csrf(employee),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["name"] == "Study group"
    assert {member["user_id"] for member in body["members"]} == {
        world.employee_id,
        world.colleague_id,
    }


def test_send_list_and_page_message_history(sign_in, world):
    employee = sign_in("employee1")
    sent = employee.post(
        f"/api/conversations/{world.conversation_id}/messages",
        json={"body": "Second message"},
        headers=csrf(employee),
    )
    assert sent.status_code == 201, sent.text
    assert sent.json()["is_mine"] is True
    assert sent.json()["attachments"] == []
    own_summary = employee.get("/api/conversations").json()["conversations"][0]
    assert own_summary["last_message_id"] == sent.json()["id"]
    assert own_summary["last_received_message_id"] == world.message_id
    recipient = sign_in("colleague")
    recipient_summary = recipient.get("/api/conversations").json()["conversations"][0]
    assert recipient_summary["last_received_message_id"] == sent.json()["id"]

    history = employee.get(f"/api/conversations/{world.conversation_id}/messages")
    assert history.status_code == 200
    assert [item["body"] for item in history.json()["messages"]] == [
        "First message",
        "Second message",
    ]

    older = employee.get(
        f"/api/conversations/{world.conversation_id}/messages",
        params={"limit": 1, "before_id": sent.json()["id"]},
    )
    assert [item["body"] for item in older.json()["messages"]] == ["First message"]


def test_non_member_gets_not_found_for_messages(sign_in, world):
    outsider = sign_in("outsider")
    response = outsider.get(f"/api/conversations/{world.conversation_id}/messages")
    assert response.status_code == 404
    response = outsider.post(
        f"/api/conversations/{world.conversation_id}/messages",
        json={"body": "Hello?"},
        headers=csrf(outsider),
    )
    assert response.status_code == 404


def test_reporting_endpoints_still_work_after_extraction(sign_in, world):
    employee = sign_in("employee1")
    reportable = employee.get(f"/api/messages/{world.message_id}")
    assert reportable.status_code == 200, reportable.text
    assert reportable.json()["conversation_name"] == "Team"

    reported = employee.post(
        f"/api/messages/{world.message_id}/reports",
        json={"reason": "Needs a look"},
        headers=csrf(employee),
    )
    assert reported.status_code == 204, reported.text

    reviewer = sign_in("reviewer1")
    reports = reviewer.get("/api/admin/reports")
    assert reports.status_code == 200, reports.text
    assert reports.json()["total"] == 1


def test_unauthenticated_websocket_is_rejected(sign_in, world):
    sign_in("employee1")  # installs the database override
    anonymous = TestClient(app, base_url="https://testserver")
    with pytest.raises(WebSocketDisconnect):
        with anonymous.websocket_connect("/api/ws/chat"):
            pass


def test_employee_password_step_cannot_open_chat_websocket(sign_in, world):
    sign_in("colleague")  # Install the isolated database override.
    client = TestClient(app, base_url="https://testserver")
    client.get("/api/auth/csrf")
    login_rate_limiter.reset()
    result = client.post("/api/auth/login", json={
        "email": "employee1@sample.test", "password": PASSWORD,
    }, headers=csrf(client))
    assert result.status_code == 200
    assert result.json()["mfa_setup_required"] is True
    with pytest.raises(WebSocketDisconnect):
        with ws_connect(client):
            pass


def test_websocket_message_reaches_both_members(sign_in, world):
    employee = sign_in("employee1")
    colleague = sign_in("colleague")
    with ws_connect(employee) as employee_socket:
        with ws_connect(colleague) as colleague_socket:
            employee_socket.send_json(
                {
                    "type": "send_message",
                    "conversation_id": world.conversation_id,
                    "body": "Live hello",
                }
            )
            sender_event = employee_socket.receive_json()
            peer_event = colleague_socket.receive_json()
    assert sender_event["type"] == "message.created"
    assert sender_event["message"]["body"] == "Live hello"
    assert sender_event["message"]["is_mine"] is True
    assert peer_event["type"] == "message.created"
    assert peer_event["message"]["body"] == "Live hello"
    assert peer_event["message"]["is_mine"] is False
    assert peer_event["message"]["attachments"] == []


def test_rest_send_is_broadcast_to_connected_members(sign_in, world):
    employee = sign_in("employee1")
    colleague = sign_in("colleague")
    with ws_connect(colleague) as colleague_socket:
        sent = employee.post(
            f"/api/conversations/{world.conversation_id}/messages",
            json={"body": "Sent over REST"},
            headers=csrf(employee),
        )
        assert sent.status_code == 201, sent.text
        event = colleague_socket.receive_json()
    assert event["type"] == "message.created"
    assert event["message"]["body"] == "Sent over REST"
    assert event["message"]["is_mine"] is False


def test_websocket_rejects_non_member_conversation(sign_in, world, database):
    outsider = sign_in("outsider")
    with ws_connect(outsider) as socket:
        socket.send_json(
            {
                "type": "send_message",
                "conversation_id": world.conversation_id,
                "body": "Not a member",
            }
        )
        event = socket.receive_json()
    assert event["type"] == "error"
    bodies = database.scalars(select(Message.body)).all()
    assert "Not a member" not in bodies
    denial = database.scalar(select(AuditEvent).where(AuditEvent.event_type == "websocket_message_denied"))
    assert denial is not None
    assert denial.actor_user_id == world.outsider_id
    assert denial.organisation_id == database.get(User, world.outsider_id).organisation_id
    assert denial.target_id == world.conversation_id
    assert denial.outcome == "denied"
    assert denial.request_id
    assert "Not a member" not in denial.details


def test_removed_group_member_stops_receiving_messages_on_open_socket(sign_in, world):
    admin = sign_in("admin1")
    employee = sign_in("employee1")
    removed_member = sign_in("colleague")
    group_id = world.conversation_id
    with ws_connect(removed_member) as socket:
        removed = admin.delete(
            f"/api/groups/{group_id}/members/{world.colleague_id}",
            headers=csrf(admin),
        )
        assert removed.status_code == 200, removed.text
        sent = employee.post(
            f"/api/conversations/{group_id}/messages",
            json={"body": "After removal"},
            headers=csrf(employee),
        )
        assert sent.status_code == 201, sent.text

        socket.send_json({
            "type": "send_message",
            "conversation_id": group_id,
            "body": "Membership check",
        })
        assert socket.receive_json() == {"type": "error", "detail": "Conversation not found."}


@pytest.mark.parametrize("revocation", ["logout", "password_change", "expiry"])
def test_invalid_session_stops_live_delivery(sign_in, world, database, revocation):
    employee = sign_in("employee1")
    stale = sign_in("colleague")
    with ws_connect(stale) as socket:
        if revocation == "logout":
            assert stale.post("/api/auth/logout", headers=csrf(stale)).status_code == 204
        elif revocation == "password_change":
            assert stale.post("/api/auth/password", headers=csrf(stale), json={
                "current_password": PASSWORD, "new_password": "a different password for the test",
            }).status_code == 204
        else:
            session = database.scalar(select(AuthSession).where(
                AuthSession.token_hash == token_hash(stale.cookies[SESSION_COOKIE]),
            ))
            session.expires_at = 0
            database.commit()
        sent = employee.post(f"/api/conversations/{world.conversation_id}/messages",
                             json={"body": "After session invalidation"}, headers=csrf(employee))
        assert sent.status_code == 201
        socket.send_json({
            "type": "send_message", "conversation_id": world.conversation_id, "body": "Membership check",
        })
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 1008
