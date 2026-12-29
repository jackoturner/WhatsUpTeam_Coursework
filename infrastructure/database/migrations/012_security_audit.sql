ALTER TABLE organisations
    ADD COLUMN require_confidential_attachments BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE audit_events
    ADD COLUMN outcome VARCHAR(16) NOT NULL DEFAULT 'success',
    ADD COLUMN reason_code VARCHAR(64) NULL,
    ADD COLUMN request_id VARCHAR(32) NULL,
    ADD COLUMN target_type VARCHAR(32) NULL,
    ADD COLUMN target_id INT NULL;
