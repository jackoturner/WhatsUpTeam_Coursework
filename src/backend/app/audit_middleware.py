"""Record rejected API actions after the request database session has closed."""

from uuid import uuid4

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.services.access import client_ip
from app.services.audit import record_outcome, request_id

REASONS = {
    400: "invalid_request",
    401: "authentication_required",
    403: "permission_denied",
    404: "resource_unavailable",
    409: "state_conflict",
    413: "body_too_large",
    415: "unsupported_file_type",
    422: "validation_failed",
    429: "rate_limit_exceeded",
}

AUTH_FAILURES = {
    "/api/auth/login": "login_failed",
    "/api/auth/login/mfa": "mfa_login_failed",
    "/api/auth/mfa/setup": "mfa_setup_failed",
    "/api/auth/mfa/confirm": "mfa_confirmation_failed",
    "/api/auth/account-link": "account_link_rejected",
    "/api/auth/password": "password_change_rejected",
}

TARGETS = (
    ("file_id", "attachment"),
    ("request_id", "membership_request"),
    ("report_id", "report"),
    ("manager_id", "user"),
    ("member_id", "user"),
    ("user_id", "user"),
    ("thread_id", "external_thread"),
    ("message_id", "message"),
    ("conversation_id", "conversation"),
    ("group_id", "conversation"),
)


def _target(connection: HTTPConnection) -> tuple[str | None, int | None]:
    for key, kind in TARGETS:
        value = str(connection.path_params.get(key, ""))
        if value.isascii() and value.isdecimal() and len(value) <= 10 and int(value) <= 2_147_483_647:
            return kind, int(value)
    return None, None


def _event_type(method: str, route: str, status_code: int, reason: str) -> str:
    if reason == "csrf_invalid":
        return "csrf_rejected"
    if status_code >= 500:
        return "api_action_failed"
    if status_code == 429:
        return "rate_limit_blocked"
    if route in AUTH_FAILURES:
        return AUTH_FAILURES[route]
    if route == "/api/admin/users/{user_id}" and method == "PATCH":
        return "user_update_denied"
    if "/attachments" in route:
        return "attachment_action_rejected"
    if status_code in (401, 403, 404):
        return "access_denied"
    return "request_rejected"


def _record_http_outcome(connection: HTTPConnection, status_code: int) -> None:
    route = getattr(connection.scope.get("route"), "path", "")
    path = connection.scope["path"].removeprefix(connection.scope.get("root_path", "").rstrip("/"))
    if not route or not path.startswith("/api/") or (status_code not in REASONS and status_code < 500):
        return
    # Included FastAPI routers may expose their original template in the scope.
    if not route.startswith("/api/"):
        route = f"/api{route}"
    reason = getattr(connection.state, "audit_reason", None) or REASONS.get(status_code, "server_error")
    # An anonymous session check is part of opening the sign-in page.
    if route == "/api/auth/me" and reason == "authentication_required":
        return
    method = connection.scope["method"]
    kind, identifier = _target(connection)
    note = getattr(connection.state, "audit_note", "")
    record_outcome(
        connection,
        event_type=_event_type(method, route, status_code, reason),
        outcome="failed" if status_code >= 500 else "denied",
        reason_code=reason,
        source_ip=client_ip(connection),
        details=f"{method} {route} returned {status_code}. {note}".strip(),
        target_type=kind,
        target_id=identifier,
    )


class SecurityAuditMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return

        identifier = uuid4().hex
        token = request_id.set(identifier)
        scope.setdefault("state", {})
        status_code = 0

        async def send_response(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = identifier
            await send(message)

        try:
            try:
                await self.app(scope, receive, send_response)
            except Exception:
                if scope["type"] == "http":
                    status_code = 500
                raise
            finally:
                if status_code >= 400:
                    await run_in_threadpool(_record_http_outcome, HTTPConnection(scope), status_code)
        finally:
            request_id.reset(token)
