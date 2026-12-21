CREATE TABLE IF NOT EXISTS group_manager_assignments (
    conversation_id INT NOT NULL,
    user_id INT NOT NULL,
    PRIMARY KEY (conversation_id, user_id),
    FOREIGN KEY (conversation_id) REFERENCES conversations (id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS account_links (
    user_id INT NOT NULL,
    purpose VARCHAR(16) NOT NULL,
    token_hash CHAR(64) NOT NULL UNIQUE,
    expires_at BIGINT NOT NULL,
    PRIMARY KEY (user_id, purpose),
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS account_mfa (
    user_id INT NOT NULL PRIMARY KEY,
    encrypted_secret VARCHAR(255) NOT NULL,
    pending_session CHAR(64) NULL,
    last_step BIGINT NULL,
    recovery_hash CHAR(64) NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
