-- Realistic development & security-testing seed data.
-- Safe to rerun: inserts missing organisations, users, conversations, messages,
-- reports, audit events, and attachment metadata without replacing existing rows.
-- Older demo users with no sign-in email receive their documented address.
-- All seeded accounts use the local development password: password

-- ---------------------------------------------------------------------------
-- Organisations
-- ---------------------------------------------------------------------------
INSERT INTO organisations (name)
SELECT 'Northbridge Capital Ltd'
WHERE NOT EXISTS (
    SELECT 1 FROM organisations WHERE name = 'Northbridge Capital Ltd'
);

INSERT INTO organisations (name)
SELECT 'Vanguard Legal LLP'
WHERE NOT EXISTS (
    SELECT 1 FROM organisations WHERE name = 'Vanguard Legal LLP'
);

INSERT INTO organisations (name)
SELECT 'Harbour Health Systems'
WHERE NOT EXISTS (
    SELECT 1 FROM organisations WHERE name = 'Harbour Health Systems'
);

SET @org_a_id = (
    SELECT id FROM organisations WHERE name = 'Northbridge Capital Ltd' ORDER BY id LIMIT 1
);
SET @org_b_id = (
    SELECT id FROM organisations WHERE name = 'Vanguard Legal LLP' ORDER BY id LIMIT 1
);
SET @org_c_id = (
    SELECT id FROM organisations WHERE name = 'Harbour Health Systems' ORDER BY id LIMIT 1
);

-- Demo identities and login addresses for the three synthetic workspaces.
SET @demo_password_hash = 'pbkdf2_sha256$600000$7bO1gJB_5CMl6DH7YUbqIQ$4cc3438895615b345f9410526c834ab048849f3ffaec267afb4dd35bc13f9d11';
SET @alternate_demo_password_hash = 'pbkdf2_sha256$600000$bvaJez5zUAzz4EmgzLjFdA$4e51d57ddf86f60dbb82f30bb3ee58ed6be9a65359834f18b7dc5ea231350b76';

CREATE TEMPORARY TABLE demo_accounts (
    username VARCHAR(32) PRIMARY KEY,
    email VARCHAR(254) COLLATE utf8mb4_bin NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL,
    role VARCHAR(32) NOT NULL,
    organisation_id INT NOT NULL,
    is_active BOOLEAN NOT NULL,
    password_hash VARCHAR(255) NOT NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

INSERT INTO demo_accounts (username, email, display_name, role, organisation_id, is_active, password_hash)
VALUES
    ('daniel.reed', 'daniel.reed@northbridge.test', 'Daniel Reed', 'employee', @org_a_id, TRUE, @demo_password_hash),
    ('hannah.chen', 'hannah.chen@northbridge.test', 'Hannah Chen', 'employee', @org_a_id, TRUE, @demo_password_hash),
    ('priya.nair', 'priya.nair@northbridge.test', 'Priya Nair', 'employee', @org_a_id, TRUE, @demo_password_hash),
    ('marcus.patel', 'marcus.patel@northbridge.test', 'Marcus Patel', 'group_manager', @org_a_id, TRUE, @demo_password_hash),
    ('claire.bennett', 'claire.bennett@northbridge.test', 'Claire Bennett', 'org_admin', @org_a_id, TRUE, @alternate_demo_password_hash),
    ('isha.malik', 'isha.malik@northbridge.test', 'Isha Malik', 'security_reviewer', @org_a_id, TRUE, @demo_password_hash),
    ('elliot.shaw', 'elliot.shaw@northbridge.test', 'Elliot Shaw', 'user_admin', @org_a_id, TRUE, @demo_password_hash),
    ('oliver.ward', 'oliver.ward@northbridge.test', 'Oliver Ward', 'employee', @org_a_id, FALSE, @demo_password_hash),
    ('elena.rossi', 'elena.rossi@vanguard.test', 'Elena Rossi', 'employee', @org_b_id, TRUE, @demo_password_hash),
    ('maya.desai', 'maya.desai@vanguard.test', 'Maya Desai', 'employee', @org_b_id, TRUE, @demo_password_hash),
    ('james.okafor', 'james.okafor@vanguard.test', 'James Okafor', 'employee', @org_b_id, TRUE, @demo_password_hash),
    ('sofia.martin', 'sofia.martin@vanguard.test', 'Sofia Martin', 'group_manager', @org_b_id, TRUE, @demo_password_hash),
    ('david.kim', 'david.kim@vanguard.test', 'David Kim', 'org_admin', @org_b_id, TRUE, @alternate_demo_password_hash),
    ('morgan.ellis', 'morgan.ellis@vanguard.test', 'Morgan Ellis', 'security_reviewer', @org_b_id, TRUE, @demo_password_hash),
    ('amina.yusuf', 'amina.yusuf@harbour.test', 'Amina Yusuf', 'employee', @org_c_id, TRUE, @demo_password_hash),
    ('leo.brooks', 'leo.brooks@harbour.test', 'Leo Brooks', 'employee', @org_c_id, TRUE, @demo_password_hash),
    ('nina.shah', 'nina.shah@harbour.test', 'Nina Shah', 'employee', @org_c_id, TRUE, @demo_password_hash),
    ('sam.irvine', 'sam.irvine@harbour.test', 'Sam Irvine', 'group_manager', @org_c_id, TRUE, @demo_password_hash),
    ('rachel.tan', 'rachel.tan@harbour.test', 'Rachel Tan', 'org_admin', @org_c_id, TRUE, @demo_password_hash),
    ('naomi.gray', 'naomi.gray@harbour.test', 'Naomi Gray', 'security_reviewer', @org_c_id, TRUE, @demo_password_hash);

INSERT INTO users (username, email, display_name, password_hash, role, organisation_id, is_active)
SELECT demo.username, demo.email, demo.display_name, demo.password_hash, demo.role,
    demo.organisation_id, demo.is_active
FROM demo_accounts AS demo
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = demo.username)
  AND NOT EXISTS (SELECT 1 FROM users WHERE email = demo.email);

-- Older development volumes may have these identities without login addresses.
UPDATE users AS account
JOIN demo_accounts AS demo
    ON account.username = demo.username AND account.organisation_id = demo.organisation_id
LEFT JOIN users AS email_owner ON email_owner.email = demo.email
SET account.email = demo.email
WHERE account.email IS NULL AND account.is_invited = FALSE AND email_owner.id IS NULL;

DROP TEMPORARY TABLE demo_accounts;

-- Resolve User IDs
SET @daniel_id = (SELECT id FROM users WHERE username = 'daniel.reed' ORDER BY id LIMIT 1);
SET @hannah_id = (SELECT id FROM users WHERE username = 'hannah.chen' ORDER BY id LIMIT 1);
SET @priya_id  = (SELECT id FROM users WHERE username = 'priya.nair' ORDER BY id LIMIT 1);
SET @marcus_id = (SELECT id FROM users WHERE username = 'marcus.patel' ORDER BY id LIMIT 1);
SET @claire_id = (SELECT id FROM users WHERE username = 'claire.bennett' ORDER BY id LIMIT 1);
SET @elena_id  = (SELECT id FROM users WHERE username = 'elena.rossi' ORDER BY id LIMIT 1);
SET @david_id  = (SELECT id FROM users WHERE username = 'david.kim' ORDER BY id LIMIT 1);

-- ---------------------------------------------------------------------------
-- Conversations
-- ---------------------------------------------------------------------------
INSERT INTO conversations (organisation_id, kind, name, created_at)
SELECT @org_a_id, 'group', 'Northbridge Core Team', UNIX_TIMESTAMP()
WHERE NOT EXISTS (
    SELECT 1 FROM conversations
    WHERE organisation_id = @org_a_id AND kind = 'group' AND name = 'Northbridge Core Team'
);

INSERT INTO conversations (organisation_id, kind, name, created_at)
SELECT @org_a_id, 'group', 'Q4 Security Review', UNIX_TIMESTAMP()
WHERE NOT EXISTS (
    SELECT 1 FROM conversations
    WHERE organisation_id = @org_a_id AND kind = 'group' AND name = 'Q4 Security Review'
);

INSERT INTO conversations (organisation_id, kind, name, created_at)
SELECT @org_a_id, 'direct', 'daniel-hannah-direct', UNIX_TIMESTAMP()
WHERE NOT EXISTS (
    SELECT 1 FROM conversations
    WHERE organisation_id = @org_a_id AND kind = 'direct' AND name = 'daniel-hannah-direct'
);

INSERT INTO conversations (organisation_id, kind, name, created_at)
SELECT @org_b_id, 'group', 'Vanguard M&A Confidential', UNIX_TIMESTAMP()
WHERE NOT EXISTS (
    SELECT 1 FROM conversations
    WHERE organisation_id = @org_b_id AND kind = 'group' AND name = 'Vanguard M&A Confidential'
);

SET @core_group_id = (
    SELECT id FROM conversations
    WHERE organisation_id = @org_a_id AND kind = 'group' AND name = 'Northbridge Core Team'
    ORDER BY id LIMIT 1
);
SET @security_group_id = (
    SELECT id FROM conversations
    WHERE organisation_id = @org_a_id AND kind = 'group' AND name = 'Q4 Security Review'
    ORDER BY id LIMIT 1
);
SET @direct_conv_id = (
    SELECT id FROM conversations
    WHERE organisation_id = @org_a_id AND kind = 'direct' AND name = 'daniel-hannah-direct'
    ORDER BY id LIMIT 1
);
SET @org_b_group_id = (
    SELECT id FROM conversations
    WHERE organisation_id = @org_b_id AND kind = 'group' AND name = 'Vanguard M&A Confidential'
    ORDER BY id LIMIT 1
);

-- ---------------------------------------------------------------------------
-- Conversation Members
-- ---------------------------------------------------------------------------
INSERT INTO conversation_members (conversation_id, user_id)
SELECT @core_group_id, member_id
FROM (
    SELECT @claire_id AS member_id
    UNION SELECT @hannah_id
    UNION SELECT @priya_id
    UNION SELECT @marcus_id
    UNION SELECT @daniel_id
) AS core_members
WHERE member_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1 FROM conversation_members
      WHERE conversation_id = @core_group_id AND user_id = member_id
  );

INSERT INTO conversation_members (conversation_id, user_id)
SELECT @security_group_id, member_id
FROM (
    SELECT @claire_id AS member_id
    UNION SELECT @hannah_id
    UNION SELECT @priya_id
    UNION SELECT @marcus_id
    UNION SELECT @daniel_id
) AS sec_members
WHERE member_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1 FROM conversation_members
      WHERE conversation_id = @security_group_id AND user_id = member_id
  );

-- Direct chat restricted ONLY to Daniel Reed and Hannah Chen (T01 & T07 outsider tests)
INSERT INTO conversation_members (conversation_id, user_id)
SELECT @direct_conv_id, member_id
FROM (
    SELECT @daniel_id AS member_id
    UNION SELECT @hannah_id
) AS direct_members
WHERE member_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1 FROM conversation_members
      WHERE conversation_id = @direct_conv_id AND user_id = member_id
  );

-- Org B private group restricted ONLY to Elena Rossi and David Kim (T02 cross-org tests)
INSERT INTO conversation_members (conversation_id, user_id)
SELECT @org_b_group_id, member_id
FROM (
    SELECT @elena_id AS member_id
    UNION SELECT @david_id
) AS org_b_members
WHERE member_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1 FROM conversation_members
      WHERE conversation_id = @org_b_group_id AND user_id = member_id
  );

-- ---------------------------------------------------------------------------
-- Messages
-- ---------------------------------------------------------------------------
INSERT INTO messages (conversation_id, sender_id, body, created_at)
SELECT @core_group_id, @hannah_id,
       'Welcome to Northbridge Core Team. Please keep client portfolio notes confidential.',
       UNIX_TIMESTAMP() - 3600
WHERE NOT EXISTS (
    SELECT 1 FROM messages
    WHERE conversation_id = @core_group_id
      AND sender_id = @hannah_id
      AND body = 'Welcome to Northbridge Core Team. Please keep client portfolio notes confidential.'
);

INSERT INTO messages (conversation_id, sender_id, body, created_at)
SELECT @core_group_id, @daniel_id,
       'Understood. I will upload the Q4 onboarding checklist shortly.',
       UNIX_TIMESTAMP() - 3000
WHERE NOT EXISTS (
    SELECT 1 FROM messages
    WHERE conversation_id = @core_group_id
      AND sender_id = @daniel_id
      AND body = 'Understood. I will upload the Q4 onboarding checklist shortly.'
);

INSERT INTO messages (conversation_id, sender_id, body, created_at)
SELECT @security_group_id, @hannah_id,
       'Security reminder: verify sender identity before opening any external link.',
       UNIX_TIMESTAMP() - 2400
WHERE NOT EXISTS (
    SELECT 1 FROM messages
    WHERE conversation_id = @security_group_id
      AND sender_id = @hannah_id
      AND body = 'Security reminder: verify sender identity before opening any external link.'
);

INSERT INTO messages (conversation_id, sender_id, body, created_at)
SELECT @security_group_id, @marcus_id,
       'Group managers will audit channel membership every Friday.',
       UNIX_TIMESTAMP() - 1800
WHERE NOT EXISTS (
    SELECT 1 FROM messages
    WHERE conversation_id = @security_group_id
      AND sender_id = @marcus_id
      AND body = 'Group managers will audit channel membership every Friday.'
);

INSERT INTO messages (conversation_id, sender_id, body, created_at)
SELECT @direct_conv_id, @hannah_id,
       'Hi Daniel, attaching the restricted treasury audit notes for our review only.',
       UNIX_TIMESTAMP() - 1200
WHERE NOT EXISTS (
    SELECT 1 FROM messages
    WHERE conversation_id = @direct_conv_id
      AND sender_id = @hannah_id
      AND body = 'Hi Daniel, attaching the restricted treasury audit notes for our review only.'
);

INSERT INTO messages (conversation_id, sender_id, body, created_at)
SELECT @core_group_id, @hannah_id,
       'Shared an attachment: northbridge-onboarding.txt',
       UNIX_TIMESTAMP() - 600
WHERE NOT EXISTS (
    SELECT 1 FROM messages
    WHERE conversation_id = @core_group_id
      AND sender_id = @hannah_id
      AND body = 'Shared an attachment: northbridge-onboarding.txt'
);

INSERT INTO messages (conversation_id, sender_id, body, created_at)
SELECT @org_b_group_id, @elena_id,
       'Confidential: Vanguard Legal merger brief is ready for partner review.',
       UNIX_TIMESTAMP() - 500
WHERE NOT EXISTS (
    SELECT 1 FROM messages
    WHERE conversation_id = @org_b_group_id
      AND sender_id = @elena_id
      AND body = 'Confidential: Vanguard Legal merger brief is ready for partner review.'
);

SET @core_att_msg_id = (
    SELECT id FROM messages
    WHERE conversation_id = @core_group_id
      AND sender_id = @hannah_id
      AND body = 'Shared an attachment: northbridge-onboarding.txt'
    ORDER BY id LIMIT 1
);

SET @direct_att_msg_id = (
    SELECT id FROM messages
    WHERE conversation_id = @direct_conv_id
      AND sender_id = @hannah_id
      AND body = 'Hi Daniel, attaching the restricted treasury audit notes for our review only.'
    ORDER BY id LIMIT 1
);

SET @org_b_att_msg_id = (
    SELECT id FROM messages
    WHERE conversation_id = @org_b_group_id
      AND sender_id = @elena_id
      AND body = 'Confidential: Vanguard Legal merger brief is ready for partner review.'
    ORDER BY id LIMIT 1
);

SET @report_message_id = (
    SELECT id FROM messages
    WHERE conversation_id = @security_group_id
      AND sender_id = @hannah_id
      AND body = 'Security reminder: verify sender identity before opening any external link.'
    ORDER BY id LIMIT 1
);

-- ---------------------------------------------------------------------------
-- Message Reports & Audit Events
-- ---------------------------------------------------------------------------
INSERT INTO message_reports (
    message_id, reporter_id, reason, created_at, review_status
)
SELECT
    @report_message_id,
    @daniel_id,
    'Sample report for testing the administrator review workflow.',
    UNIX_TIMESTAMP() - 900,
    'open'
WHERE NOT EXISTS (
    SELECT 1 FROM message_reports
    WHERE message_id = @report_message_id AND reporter_id = @daniel_id
);

INSERT INTO audit_events (
    organisation_id, event_type, actor_user_id, source_ip, details, occurred_at
)
SELECT
    @org_a_id,
    'message_reported',
    @daniel_id,
    '127.0.0.1',
    CONCAT('Message ', @report_message_id, ' reported.'),
    UNIX_TIMESTAMP() - 900
WHERE NOT EXISTS (
    SELECT 1 FROM audit_events
    WHERE organisation_id = @org_a_id
      AND event_type = 'message_reported'
      AND details = CONCAT('Message ', @report_message_id, ' reported.')
);

-- ---------------------------------------------------------------------------
-- Stored Files (Attachments)
-- ---------------------------------------------------------------------------
-- 1) Org A shared group attachment (Northbridge Core Team)
INSERT INTO stored_files (
    conversation_id, message_id, owner_user_id, uploaded_by_user_id,
    storage_key, original_filename, content_type, size_bytes, is_confidential, created_at
)
SELECT
    @core_group_id, @core_att_msg_id, NULL, @hannah_id,
    '00000000000000000000000000000001',
    'northbridge-onboarding.txt',
    'text/plain',
    LENGTH(CONCAT(
        'Sample development-only attachment for testing downloads and confidential-file labels.',
        CHAR(10)
    )),
    TRUE,
    UNIX_TIMESTAMP() - 600
WHERE NOT EXISTS (
    SELECT 1 FROM stored_files WHERE storage_key = '00000000000000000000000000000001'
);

-- 2) Org B confidential attachment (Vanguard M&A Confidential — for T02)
INSERT INTO stored_files (
    conversation_id, message_id, owner_user_id, uploaded_by_user_id,
    storage_key, original_filename, content_type, size_bytes, is_confidential, created_at
)
SELECT
    @org_b_group_id, @org_b_att_msg_id, NULL, @elena_id,
    '00000000000000000000000000000002',
    'vanguard-merger-brief.txt',
    'text/plain',
    76,
    TRUE,
    UNIX_TIMESTAMP() - 500
WHERE NOT EXISTS (
    SELECT 1 FROM stored_files WHERE storage_key = '00000000000000000000000000000002'
);

-- 3) Org A restricted direct-chat attachment (daniel-hannah-direct — for T01 & T07)
INSERT INTO stored_files (
    conversation_id, message_id, owner_user_id, uploaded_by_user_id,
    storage_key, original_filename, content_type, size_bytes, is_confidential, created_at
)
SELECT
    @direct_conv_id, @direct_att_msg_id, NULL, @hannah_id,
    '00000000000000000000000000000003',
    'treasury-audit-notes.txt',
    'text/plain',
    80,
    TRUE,
    UNIX_TIMESTAMP() - 1200
WHERE NOT EXISTS (
    SELECT 1 FROM stored_files WHERE storage_key = '00000000000000000000000000000003'
);
