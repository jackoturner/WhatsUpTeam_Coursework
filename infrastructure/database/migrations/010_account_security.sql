-- Expand an existing schema and assign joined groups to existing managers once.
SET @upgrade_group_manager_scope = EXISTS (
    SELECT 1 FROM information_schema.check_constraints
    WHERE constraint_schema = DATABASE() AND constraint_name = 'ck_users_role'
      AND check_clause NOT LIKE '%security_reviewer%'
);

SET @ddl = IF(EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'is_invited'
), 'DO 0', 'ALTER TABLE users ADD COLUMN is_invited BOOLEAN NOT NULL DEFAULT FALSE');
PREPARE schema_change FROM @ddl;
EXECUTE schema_change;
DEALLOCATE PREPARE schema_change;

SET @ddl = IF(EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'auth_sessions' AND column_name = 'mfa_verified'
), 'DO 0', 'ALTER TABLE auth_sessions ADD COLUMN mfa_verified BOOLEAN NOT NULL DEFAULT FALSE');
PREPARE schema_change FROM @ddl;
EXECUTE schema_change;
DEALLOCATE PREPARE schema_change;

CREATE TABLE IF NOT EXISTS group_manager_assignments (
    conversation_id INT NOT NULL,
    user_id INT NOT NULL,
    PRIMARY KEY (conversation_id, user_id),
    FOREIGN KEY (conversation_id) REFERENCES conversations (id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

INSERT IGNORE INTO group_manager_assignments (conversation_id, user_id)
SELECT member.conversation_id, member.user_id
FROM conversation_members AS member
JOIN conversations AS chat ON chat.id = member.conversation_id AND chat.kind = 'group'
JOIN users AS account ON account.id = member.user_id AND account.organisation_id = chat.organisation_id
WHERE @upgrade_group_manager_scope AND account.role = 'group_manager' AND account.is_active = TRUE;

ALTER TABLE users
    DROP CHECK ck_users_role,
    ADD CONSTRAINT ck_users_role CHECK (role IN ('employee', 'group_manager', 'user_admin', 'security_reviewer', 'org_admin'));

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
