ALTER TABLE external_threads ADD COLUMN introduction VARCHAR(200) NULL;

ALTER TABLE external_reports
    MODIFY COLUMN message_id INT NULL,
    ADD COLUMN request_thread_id INT NULL,
    ADD CONSTRAINT uq_external_request_report UNIQUE (request_thread_id),
    ADD CONSTRAINT fk_external_report_request FOREIGN KEY (request_thread_id) REFERENCES external_threads (id),
    ADD CONSTRAINT ck_external_report_target CHECK ((message_id IS NULL) <> (request_thread_id IS NULL));

CREATE TABLE IF NOT EXISTS external_user_blocks (
    organisation_id INT NOT NULL,
    blocked_user_id INT NOT NULL,
    PRIMARY KEY (organisation_id, blocked_user_id),
    FOREIGN KEY (organisation_id) REFERENCES organisations (id),
    FOREIGN KEY (blocked_user_id) REFERENCES users (id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
