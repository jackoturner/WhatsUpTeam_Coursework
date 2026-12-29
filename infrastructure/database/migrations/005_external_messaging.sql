CREATE TABLE IF NOT EXISTS external_threads (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    first_user_id INT NOT NULL,
    second_user_id INT NOT NULL,
    requester_id INT NOT NULL,
    status VARCHAR(16) NOT NULL,
    CONSTRAINT uq_external_thread_pair UNIQUE (first_user_id, second_user_id),
    CONSTRAINT ck_external_thread_pair CHECK (first_user_id < second_user_id),
    CONSTRAINT ck_external_requester CHECK (requester_id IN (first_user_id, second_user_id)),
    CONSTRAINT ck_external_thread_status CHECK (status IN ('pending', 'accepted', 'declined')),
    FOREIGN KEY (first_user_id) REFERENCES users (id),
    FOREIGN KEY (second_user_id) REFERENCES users (id),
    FOREIGN KEY (requester_id) REFERENCES users (id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS external_messages (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    thread_id INT NOT NULL,
    sender_id INT NOT NULL,
    body VARCHAR(500) NOT NULL,
    created_at BIGINT NOT NULL,
    FOREIGN KEY (thread_id) REFERENCES external_threads (id),
    FOREIGN KEY (sender_id) REFERENCES users (id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS external_reports (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    message_id INT NOT NULL,
    reporter_id INT NOT NULL,
    organisation_id INT NOT NULL,
    reason VARCHAR(500) NOT NULL,
    created_at BIGINT NOT NULL,
    CONSTRAINT uq_external_report UNIQUE (message_id, reporter_id),
    FOREIGN KEY (message_id) REFERENCES external_messages (id),
    FOREIGN KEY (reporter_id) REFERENCES users (id),
    FOREIGN KEY (organisation_id) REFERENCES organisations (id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS external_blocks (
    organisation_id INT NOT NULL,
    blocked_organisation_id INT NOT NULL,
    PRIMARY KEY (organisation_id, blocked_organisation_id),
    FOREIGN KEY (organisation_id) REFERENCES organisations (id),
    FOREIGN KEY (blocked_organisation_id) REFERENCES organisations (id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
