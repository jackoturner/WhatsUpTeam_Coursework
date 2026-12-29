-- Test data for the pipelines, only used in GitHub Actions
-- Creates alice and bob in one organisation and eve in another
-- Login is by email now, so each test user gets a ci.test email
-- The password hash gets filled in by the pipeline

-- The email column comes from migration 007, which the CI database
-- does not run, so add it here if it is missing
SET @email_exists = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'users'
    AND COLUMN_NAME = 'email'
);
SET @add_email = IF(
  @email_exists = 0,
  'ALTER TABLE users ADD COLUMN email VARCHAR(254) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL, ADD CONSTRAINT uq_users_email UNIQUE (email)',
  'SELECT 1'
);
PREPARE add_email_stmt FROM @add_email;
EXECUTE add_email_stmt;
DEALLOCATE PREPARE add_email_stmt;

INSERT INTO organisations (name)
SELECT 'Org A (CI)'
WHERE NOT EXISTS (
  SELECT 1 FROM organisations WHERE name = 'Org A (CI)'
);

INSERT INTO organisations (name)
SELECT 'Org B (CI)'
WHERE NOT EXISTS (
  SELECT 1 FROM organisations WHERE name = 'Org B (CI)'
);

SET @org_a = (
  SELECT id FROM organisations WHERE name = 'Org A (CI)'
  ORDER BY id LIMIT 1
);
SET @org_b = (
  SELECT id FROM organisations WHERE name = 'Org B (CI)'
  ORDER BY id LIMIT 1
);

INSERT INTO users (username, email, display_name, password_hash, role, organisation_id)
VALUES
  ('alice', 'alice@ci.test', 'Alice (CI)', '__CHAT_TEST_PASSWORD_HASH__', 'employee', @org_a),
  ('bob',   'bob@ci.test',   'Bob (CI)',   '__CHAT_TEST_PASSWORD_HASH__', 'employee', @org_a),
  ('eve',   'eve@ci.test',   'Eve (CI)',   '__CHAT_TEST_PASSWORD_HASH__', 'employee', @org_b)
ON DUPLICATE KEY UPDATE
  email           = VALUES(email),
  display_name    = VALUES(display_name),
  password_hash   = VALUES(password_hash),
  role            = VALUES(role),
  organisation_id = VALUES(organisation_id);

SET @alice = (SELECT id FROM users WHERE username = 'alice');
SET @bob   = (SELECT id FROM users WHERE username = 'bob');

INSERT INTO conversations (organisation_id, kind, name, created_at)
SELECT @org_a, 'direct', 'ci-seed-direct-alice-bob', UNIX_TIMESTAMP()
WHERE NOT EXISTS (
  SELECT 1 FROM conversations
  WHERE organisation_id = @org_a
    AND kind = 'direct'
    AND name = 'ci-seed-direct-alice-bob'
);

SET @conversation = (
  SELECT id FROM conversations
  WHERE organisation_id = @org_a
    AND kind = 'direct'
    AND name = 'ci-seed-direct-alice-bob'
  ORDER BY id LIMIT 1
);

INSERT INTO conversation_members (conversation_id, user_id)
SELECT @conversation, member.user_id
FROM (
  SELECT @alice AS user_id
  UNION
  SELECT @bob
) AS member
WHERE NOT EXISTS (
  SELECT 1 FROM conversation_members
  WHERE conversation_id = @conversation
    AND user_id = member.user_id
);

INSERT INTO messages (conversation_id, sender_id, body, created_at)
SELECT @conversation, @bob, 'Seed message for CI pen tests', UNIX_TIMESTAMP()
WHERE NOT EXISTS (
  SELECT 1 FROM messages
  WHERE conversation_id = @conversation
    AND sender_id = @bob
    AND body = 'Seed message for CI pen tests'
);
