"""Bring the local development database up to the schema expected by the app."""

from sqlalchemy import Engine, inspect, text

from app.database import get_engine
from app.models.account_security import AccountLink, AccountMfa
from app.models.auth_session import AuthSession
from app.models.audit_event import AuditEvent
from app.models.base import Base
from app.models.conversation import Conversation, ConversationMember, GroupManagerAssignment, GroupMembershipRequest
from app.models.external import ExternalBlock, ExternalClosure, ExternalMessage, ExternalPolicy, ExternalReport, ExternalThread, ExternalUserBlock
from app.models.message import Message
from app.models.message_report import MessageReport
from app.models.organisation import Organisation
from app.models.organisation_application import OrganisationApplication
from app.models.stored_file import StoredFile
from app.models.user import User

_REGISTERED_MODELS = (
    AccountLink,
    AccountMfa,
    AuthSession,
    AuditEvent,
    Conversation,
    ConversationMember,
    ExternalBlock,
    ExternalClosure,
    ExternalMessage,
    ExternalPolicy,
    ExternalReport,
    ExternalThread,
    ExternalUserBlock,
    GroupManagerAssignment,
    GroupMembershipRequest,
    Message,
    MessageReport,
    Organisation,
    OrganisationApplication,
    StoredFile,
    User,
)


def _ensure_columns(engine: Engine, table_name: str, definitions: dict[str, str]) -> None:
    columns = {column["name"] for column in inspect(engine).get_columns(table_name)}
    for column_name, definition in definitions.items():
        if column_name in columns:
            continue
        with engine.begin() as connection:
            # table and column names are fixed in our own code, not user input
            connection.execute(
                # nosemgrep: python.sqlalchemy.security.audit.avoid-sqlalchemy-text.avoid-sqlalchemy-text
                text(f"ALTER TABLE `{table_name}` ADD COLUMN `{column_name}` {definition}")
            )
        columns.add(column_name)


def _ensure_mysql_constraints(engine: Engine) -> None:
    inspector = inspect(engine)
    if engine.dialect.name != "mysql":
        return

    role_check = next((constraint for constraint in inspector.get_check_constraints("users")
                       if constraint["name"] == "ck_users_role"), None)
    if role_check is not None and "security_reviewer" not in role_check["sqltext"]:
        with engine.begin() as connection:
            connection.execute(text(
                "INSERT IGNORE INTO group_manager_assignments (conversation_id, user_id) "
                "SELECT member.conversation_id, member.user_id FROM conversation_members AS member "
                "JOIN conversations AS chat ON chat.id = member.conversation_id AND chat.kind = 'group' "
                "JOIN users AS account ON account.id = member.user_id AND account.organisation_id = chat.organisation_id "
                "WHERE account.role = 'group_manager' AND account.is_active = TRUE"
            ))
            connection.execute(text(
                "ALTER TABLE users DROP CHECK ck_users_role, ADD CONSTRAINT ck_users_role "
                "CHECK (role IN ('employee', 'group_manager', 'user_admin', 'security_reviewer', 'org_admin'))"
            ))

    if "request_thread_id" not in {column["name"] for column in inspector.get_columns("external_reports")}:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE external_reports MODIFY COLUMN message_id INT NULL, "
                "ADD COLUMN request_thread_id INT NULL, "
                "ADD CONSTRAINT uq_external_request_report UNIQUE (request_thread_id), "
                "ADD CONSTRAINT fk_external_report_request FOREIGN KEY (request_thread_id) REFERENCES external_threads (id), "
                "ADD CONSTRAINT ck_external_report_target CHECK ((message_id IS NULL) <> (request_thread_id IS NULL))"
            ))

    report_checks = {
        constraint.get("name")
        for constraint in inspector.get_check_constraints("message_reports")
    }
    if "ck_message_reports_review_status" not in report_checks:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE message_reports ADD CONSTRAINT "
                "ck_message_reports_review_status "
                "CHECK (review_status IN ('open', 'in_review', 'resolved'))"
            ))

    report_foreign_keys = {
        foreign_key.get("name")
        for foreign_key in inspect(engine).get_foreign_keys("message_reports")
    }
    if "fk_message_reports_reviewer" not in report_foreign_keys:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE message_reports ADD CONSTRAINT "
                "fk_message_reports_reviewer FOREIGN KEY (reviewed_by_user_id) "
                "REFERENCES users (id) ON DELETE SET NULL"
            ))

    file_indexes = {
        index["name"] for index in inspect(engine).get_indexes("stored_files")
    }
    if "ix_stored_files_message_id" not in file_indexes:
        with engine.begin() as connection:
            connection.execute(text(
                "CREATE INDEX ix_stored_files_message_id ON stored_files (message_id)"
            ))

    file_foreign_keys = {
        foreign_key.get("name")
        for foreign_key in inspect(engine).get_foreign_keys("stored_files")
    }
    if "fk_stored_files_message" not in file_foreign_keys:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE stored_files ADD CONSTRAINT fk_stored_files_message "
                "FOREIGN KEY (message_id) REFERENCES messages (id) ON DELETE CASCADE"
            ))


def upgrade_dev_schema(engine: Engine | None = None) -> None:
    active_engine = engine or get_engine()
    Base.metadata.create_all(active_engine)

    _ensure_columns(
        active_engine,
        "message_reports",
        {
            "review_status": "VARCHAR(16) NOT NULL DEFAULT 'open'",
            "reviewed_by_user_id": "INT NULL",
            "reviewed_at": "BIGINT NULL",
        },
    )
    _ensure_columns(active_engine, "stored_files", {"message_id": "INT NULL"})
    _ensure_columns(active_engine, "external_threads", {"introduction": "VARCHAR(200) NULL"})
    email_type = "VARCHAR(254) NULL"
    if active_engine.dialect.name == "mysql":
        email_type = "VARCHAR(254) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL"
    _ensure_columns(active_engine, "users", {"email": email_type, "is_invited": "BOOLEAN NOT NULL DEFAULT FALSE"})
    _ensure_columns(active_engine, "auth_sessions", {"mfa_verified": "BOOLEAN NOT NULL DEFAULT FALSE"})
    _ensure_columns(active_engine, "organisations", {"require_confidential_attachments": "BOOLEAN NOT NULL DEFAULT FALSE"})
    _ensure_columns(active_engine, "audit_events", {
        "outcome": "VARCHAR(16) NOT NULL DEFAULT 'success'",
        "reason_code": "VARCHAR(64) NULL",
        "request_id": "VARCHAR(32) NULL",
        "target_type": "VARCHAR(32) NULL",
        "target_id": "INT NULL",
    })
    inspector = inspect(active_engine)
    email_keys = inspector.get_unique_constraints("users") + inspector.get_indexes("users")
    if not any(key["name"] == "uq_users_email" for key in email_keys):
        with active_engine.begin() as connection:
            connection.execute(text("CREATE UNIQUE INDEX uq_users_email ON users (email)"))
    _ensure_mysql_constraints(active_engine)


if __name__ == "__main__":
    upgrade_dev_schema()
