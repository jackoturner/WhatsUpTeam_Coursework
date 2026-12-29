from sqlalchemy import create_engine, inspect, text

from app.dev_database import upgrade_dev_schema


def test_dev_schema_upgrade_adds_attachment_and_report_columns_without_losing_rows():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE organisations (id INTEGER PRIMARY KEY, name VARCHAR(100) NOT NULL)"
        ))
        connection.execute(text(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, organisation_id INTEGER NOT NULL)"
        ))
        connection.execute(text("INSERT INTO users VALUES (1, 1)"))
        connection.execute(text(
            "CREATE TABLE conversations (id INTEGER PRIMARY KEY)"
        ))
        connection.execute(text(
            "CREATE TABLE messages (id INTEGER PRIMARY KEY)"
        ))
        connection.execute(text(
            "CREATE TABLE message_reports ("
            "id INTEGER PRIMARY KEY, message_id INTEGER NOT NULL, reporter_id INTEGER NOT NULL, "
            "reason VARCHAR(500) NOT NULL, created_at BIGINT NOT NULL)"
        ))
        connection.execute(text(
            "CREATE TABLE stored_files ("
            "id INTEGER PRIMARY KEY, conversation_id INTEGER, owner_user_id INTEGER, "
            "uploaded_by_user_id INTEGER NOT NULL, storage_key VARCHAR(32) NOT NULL, "
            "original_filename VARCHAR(255) NOT NULL, content_type VARCHAR(100) NOT NULL, "
            "size_bytes BIGINT NOT NULL, is_confidential BOOLEAN NOT NULL, created_at BIGINT NOT NULL)"
        ))
        connection.execute(text(
            "INSERT INTO stored_files VALUES "
            "(1, 1, NULL, 1, 'sample-key', 'sample.txt', 'text/plain', 10, 1, 1)"
        ))

    upgrade_dev_schema(engine)
    upgrade_dev_schema(engine)

    file_columns = {column["name"] for column in inspect(engine).get_columns("stored_files")}
    report_columns = {column["name"] for column in inspect(engine).get_columns("message_reports")}
    email_index = next(index for index in inspect(engine).get_indexes("users") if index["name"] == "uq_users_email")
    with engine.connect() as connection:
        stored_file_count = connection.execute(
            text("SELECT COUNT(*) FROM stored_files WHERE storage_key = 'sample-key'")
        ).scalar_one()
        existing_email = connection.execute(text("SELECT email FROM users WHERE id = 1")).scalar_one()

    assert "message_id" in file_columns
    assert {"review_status", "reviewed_by_user_id", "reviewed_at"} <= report_columns
    assert inspect(engine).has_table("group_membership_requests")
    assert stored_file_count == 1
    assert email_index["unique"]
    assert existing_email is None


def test_audit_upgrade_preserves_legacy_events_and_attachment_defaults():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE organisations (id INTEGER PRIMARY KEY, name VARCHAR(100) NOT NULL)"))
        connection.execute(text("INSERT INTO organisations VALUES (1, 'Existing organisation')"))
        connection.execute(text(
            "CREATE TABLE audit_events (id INTEGER PRIMARY KEY, organisation_id INTEGER NOT NULL, "
            "event_type VARCHAR(64) NOT NULL, actor_user_id INTEGER, source_ip VARCHAR(45) NOT NULL, "
            "details VARCHAR(255) NOT NULL, occurred_at BIGINT NOT NULL)"
        ))
        connection.execute(text(
            "INSERT INTO audit_events VALUES (1, 1, 'message_reported', NULL, '127.0.0.1', 'Existing event.', 1)"
        ))

    upgrade_dev_schema(engine)
    upgrade_dev_schema(engine)

    with engine.connect() as connection:
        assert connection.execute(text(
            "SELECT event_type, outcome, request_id FROM audit_events WHERE id = 1"
        )).one() == ("message_reported", "success", None)
        assert not connection.execute(text(
            "SELECT require_confidential_attachments FROM organisations WHERE id = 1"
        )).scalar_one()
