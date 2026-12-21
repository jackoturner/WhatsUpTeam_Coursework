-- Realistic development & security-testing seed data.
-- Safe to rerun: inserts missing organisations, users, conversations, messages,
-- reports, audit events, and attachment metadata without overwriting existing rows.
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

SET @org_a_id = (
    SELECT id FROM organisations WHERE name = 'Northbridge Capital Ltd' ORDER BY id LIMIT 1
);
SET @org_b_id = (
    SELECT id FROM organisations WHERE name = 'Vanguard Legal LLP' ORDER BY id LIMIT 1
);

-- ---------------------------------------------------------------------------
-- Organisation A Users (Northbridge Capital Ltd)
-- ---------------------------------------------------------------------------
INSERT INTO users (username, display_name, password_hash, role, organisation_id, is_active)
SELECT
    'daniel.reed',
    'Daniel Reed',
    'pbkdf2_sha256$600000$7bO1gJB_5CMl6DH7YUbqIQ$4cc3438895615b345f9410526c834ab048849f3ffaec267afb4dd35bc13f9d11',
    'employee',
    @org_a_id,
    TRUE
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'daniel.reed');

INSERT INTO users (username, display_name, password_hash, role, organisation_id, is_active)
SELECT
    'hannah.chen',
    'Hannah Chen',
    'pbkdf2_sha256$600000$7bO1gJB_5CMl6DH7YUbqIQ$4cc3438895615b345f9410526c834ab048849f3ffaec267afb4dd35bc13f9d11',
    'employee',
    @org_a_id,
    TRUE
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'hannah.chen');

INSERT INTO users (username, display_name, password_hash, role, organisation_id, is_active)
SELECT
    'priya.nair',
    'Priya Nair',
    'pbkdf2_sha256$600000$7bO1gJB_5CMl6DH7YUbqIQ$4cc3438895615b345f9410526c834ab048849f3ffaec267afb4dd35bc13f9d11',
    'employee',
    @org_a_id,
    TRUE
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'priya.nair');

INSERT INTO users (username, display_name, password_hash, role, organisation_id, is_active)
SELECT
    'marcus.patel',
    'Marcus Patel',
    'pbkdf2_sha256$600000$7bO1gJB_5CMl6DH7YUbqIQ$4cc3438895615b345f9410526c834ab048849f3ffaec267afb4dd35bc13f9d11',
    'group_manager',
    @org_a_id,
    TRUE
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'marcus.patel');

INSERT INTO users (username, display_name, password_hash, role, organisation_id, is_active)
SELECT
    'claire.bennett',
    'Claire Bennett',
    'pbkdf2_sha256$600000$bvaJez5zUAzz4EmgzLjFdA$4e51d57ddf86f60dbb82f30bb3ee58ed6be9a65359834f18b7dc5ea231350b76',
    'org_admin',
    @org_a_id,
    TRUE
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'claire.bennett');

-- Disabled / inactive synthetic user for T14 (Login enumeration comparison)
INSERT INTO users (username, display_name, password_hash, role, organisation_id, is_active)
SELECT
    'oliver.ward',
    'Oliver Ward',
    'pbkdf2_sha256$600000$7bO1gJB_5CMl6DH7YUbqIQ$4cc3438895615b345f9410526c834ab048849f3ffaec267afb4dd35bc13f9d11',
    'employee',
    @org_a_id,
    FALSE
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'oliver.ward');

-- ---------------------------------------------------------------------------
-- Organisation B Users (Vanguard Legal LLP — for T02 cross-org isolation)
-- ---------------------------------------------------------------------------
INSERT INTO users (username, display_name, password_hash, role, organisation_id, is_active)
SELECT
    'elena.rossi',
    'Elena Rossi',
    'pbkdf2_sha256$600000$7bO1gJB_5CMl6DH7YUbqIQ$4cc3438895615b345f9410526c834ab048849f3ffaec267afb4dd35bc13f9d11',
    'employee',
    @org_b_id,
    TRUE
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'elena.rossi');

INSERT INTO users (username, display_name, password_hash, role, organisation_id, is_active)
SELECT
    'david.kim',
    'David Kim',
    'pbkdf2_sha256$600000$bvaJez5zUAzz4EmgzLjFdA$4e51d57ddf86f60dbb82f30bb3ee58ed6be9a65359834f18b7dc5ea231350b76',
    'org_admin',
    @org_b_id,
    TRUE
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'david.kim');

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


-- Additional workspaces and recent chats. Existing restricted fixtures are left in place.
INSERT INTO organisations (name)
SELECT 'Harbour Health Systems'
WHERE NOT EXISTS (SELECT 1 FROM organisations WHERE name = 'Harbour Health Systems');

SET @org_c_id = (
    SELECT id FROM organisations WHERE name = 'Harbour Health Systems' ORDER BY id LIMIT 1
);
SET @demo_password_hash = 'pbkdf2_sha256$600000$7bO1gJB_5CMl6DH7YUbqIQ$4cc3438895615b345f9410526c834ab048849f3ffaec267afb4dd35bc13f9d11';
SET @seed_time = UNIX_TIMESTAMP();

INSERT INTO users (username, display_name, password_hash, role, organisation_id, is_active)
SELECT demo.username, demo.display_name, @demo_password_hash, demo.role, demo.organisation_id, TRUE
FROM (
    SELECT 'maya.desai' AS username, 'Maya Desai' AS display_name, 'employee' AS role, @org_b_id AS organisation_id
    UNION ALL SELECT 'james.okafor', 'James Okafor', 'employee', @org_b_id
    UNION ALL SELECT 'sofia.martin', 'Sofia Martin', 'group_manager', @org_b_id
    UNION ALL SELECT 'amina.yusuf', 'Amina Yusuf', 'employee', @org_c_id
    UNION ALL SELECT 'leo.brooks', 'Leo Brooks', 'employee', @org_c_id
    UNION ALL SELECT 'nina.shah', 'Nina Shah', 'employee', @org_c_id
    UNION ALL SELECT 'sam.irvine', 'Sam Irvine', 'group_manager', @org_c_id
    UNION ALL SELECT 'rachel.tan', 'Rachel Tan', 'org_admin', @org_c_id
) AS demo
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = demo.username);

CREATE TEMPORARY TABLE demo_chats (
    organisation_id INT NOT NULL,
    kind VARCHAR(16) NOT NULL,
    name VARCHAR(100) NOT NULL,
    member_names JSON NOT NULL,
    message_rows JSON NOT NULL,
    conversation_id INT NULL,
    PRIMARY KEY (organisation_id, name)
);

INSERT INTO demo_chats (organisation_id, kind, name, member_names, message_rows) VALUES
(@org_a_id, 'direct', 'northbridge-daniel-priya', JSON_ARRAY('daniel.reed', 'priya.nair'), JSON_ARRAY(
    JSON_ARRAY('daniel.reed', 'Can you check whether the onboarding checklist includes the new vendor approval step?', 3200),
    JSON_ARRAY('priya.nair', 'Yes, I added the approval owner. Please review the handover section before the afternoon call.', 2700)
)),
(@org_a_id, 'direct', 'northbridge-daniel-marcus', JSON_ARRAY('daniel.reed', 'marcus.patel'), JSON_ARRAY(
    JSON_ARRAY('marcus.patel', 'Could you bring the open supplier questions to tomorrow morning''s review?', 2000),
    JSON_ARRAY('daniel.reed', 'I have two items outstanding. I will bring the revised checklist.', 1500)
)),
(@org_a_id, 'direct', 'northbridge-hannah-claire', JSON_ARRAY('hannah.chen', 'claire.bennett'), JSON_ARRAY(
    JSON_ARRAY('hannah.chen', 'We have a joiner on Monday. Can you confirm the training workspace is ready?', 1100),
    JSON_ARRAY('claire.bennett', 'The workspace is ready. Their manager will confirm the final access list.', 700)
)),
(@org_b_id, 'group', 'Vanguard Matter Operations', JSON_ARRAY('elena.rossi', 'maya.desai', 'james.okafor', 'sofia.martin', 'david.kim'), JSON_ARRAY(
    JSON_ARRAY('sofia.martin', 'This week''s matter handover is on Thursday at 10. Please add any open deadlines before Wednesday.', 5400),
    JSON_ARRAY('maya.desai', 'I have updated the filing deadline and added who will cover the afternoon calls.', 4600),
    JSON_ARRAY('david.kim', 'Please verify any unexpected file-share request with the matter owner before responding.', 3900),
    JSON_ARRAY('james.okafor', 'I received a request for the entire intake folder from an unfamiliar vendor account. Has anyone approved this?', 3400)
)),
(@org_b_id, 'direct', 'vanguard-elena-maya', JSON_ARRAY('elena.rossi', 'maya.desai'), JSON_ARRAY(
    JSON_ARRAY('elena.rossi', 'Is the client intake checklist ready for the morning call?', 3250),
    JSON_ARRAY('maya.desai', 'Yes. I added the engagement date and marked the address for confirmation.', 2650)
)),
(@org_b_id, 'direct', 'vanguard-elena-james', JSON_ARRAY('elena.rossi', 'james.okafor'), JSON_ARRAY(
    JSON_ARRAY('james.okafor', 'The courier can collect signed copies after 3. Shall I book that slot?', 2100),
    JSON_ARRAY('elena.rossi', 'Please book 3:30. I will confirm the envelope count before lunch.', 1800)
)),
(@org_b_id, 'direct', 'vanguard-sofia-david', JSON_ARRAY('sofia.martin', 'david.kim'), JSON_ARRAY(
    JSON_ARRAY('sofia.martin', 'Can we review the archived matter permissions before Friday?', 1150),
    JSON_ARRAY('david.kim', 'Yes, I can join at 11. Please bring the list of current case owners.', 650)
)),
(@org_c_id, 'group', 'Harbour Service Desk', JSON_ARRAY('amina.yusuf', 'leo.brooks', 'sam.irvine', 'rachel.tan'), JSON_ARRAY(
    JSON_ARRAY('sam.irvine', 'Let''s review the morning handover before the reception desk opens. Please flag any unresolved room bookings.', 5100),
    JSON_ARRAY('leo.brooks', 'Room 2 is free again. The booking board now reflects the revised training slot.', 4200),
    JSON_ARRAY('amina.yusuf', 'Here is the updated opening checklist for the service desk.', 3300),
    JSON_ARRAY('leo.brooks', 'There is a contractor request for admin access to the desk portal. I cannot find a corresponding service ticket.', 2800)
)),
(@org_c_id, 'group', 'Harbour Facilities Handover', JSON_ARRAY('amina.yusuf', 'nina.shah', 'sam.irvine'), JSON_ARRAY(
    JSON_ARRAY('nina.shah', 'The equipment delivery is scheduled for Friday at 9. Can someone meet the driver at reception?', 4700),
    JSON_ARRAY('sam.irvine', 'I will cover reception until 10. Please add the delivery to the handover board.', 3600),
    JSON_ARRAY('amina.yusuf', 'The delivery is on the board. I have reserved the service lift for the first half hour.', 3000)
)),
(@org_c_id, 'direct', 'harbour-amina-leo', JSON_ARRAY('amina.yusuf', 'leo.brooks'), JSON_ARRAY(
    JSON_ARRAY('leo.brooks', 'The service desk phone has been replaced. Could you test the transfer to reception after opening?', 2600),
    JSON_ARRAY('amina.yusuf', 'Transfer tested and working. I have updated the handover notes.', 1900)
)),
(@org_c_id, 'direct', 'harbour-amina-nina', JSON_ARRAY('amina.yusuf', 'nina.shah'), JSON_ARRAY(
    JSON_ARRAY('nina.shah', 'Which cupboard should I use for the spare visitor passes?', 1700),
    JSON_ARRAY('amina.yusuf', 'Use the labelled tray near reception and log the number of passes returned.', 1450)
)),
(@org_c_id, 'direct', 'harbour-sam-rachel', JSON_ARRAY('sam.irvine', 'rachel.tan'), JSON_ARRAY(
    JSON_ARRAY('sam.irvine', 'Can you confirm when new desk staff will receive their training accounts?', 1100),
    JSON_ARRAY('rachel.tan', 'They are scheduled for Monday morning. I will confirm once invitations are ready.', 800)
));

-- Reuse direct chats already created by these pairs through the app.
UPDATE demo_chats AS demo
SET conversation_id = (
    SELECT MIN(chat.id)
    FROM conversations AS chat
    JOIN conversation_members AS first_member ON first_member.conversation_id = chat.id
    JOIN users AS first_user ON first_user.id = first_member.user_id
    JOIN conversation_members AS second_member ON second_member.conversation_id = chat.id
    JOIN users AS second_user ON second_user.id = second_member.user_id
    WHERE chat.organisation_id = demo.organisation_id AND chat.kind = 'direct'
      AND first_user.organisation_id = demo.organisation_id AND second_user.organisation_id = demo.organisation_id
      AND first_user.username = JSON_UNQUOTE(JSON_EXTRACT(demo.member_names, '$[0]'))
      AND second_user.username = JSON_UNQUOTE(JSON_EXTRACT(demo.member_names, '$[1]'))
      AND (SELECT COUNT(*) FROM conversation_members WHERE conversation_id = chat.id) = 2
)
WHERE demo.kind = 'direct';

INSERT INTO conversations (organisation_id, kind, name, created_at)
SELECT demo.organisation_id, demo.kind, demo.name, @seed_time - 7200
FROM demo_chats AS demo
WHERE demo.conversation_id IS NULL
  AND NOT EXISTS (
      SELECT 1 FROM conversations AS chat
      WHERE chat.organisation_id = demo.organisation_id AND chat.kind = demo.kind AND chat.name = demo.name
  )
  AND JSON_LENGTH(demo.member_names) = (
      SELECT COUNT(*)
      FROM JSON_TABLE(demo.member_names, '$[*]' COLUMNS (username VARCHAR(32) PATH '$')) AS seed_member
      JOIN users AS account ON account.username = seed_member.username AND account.organisation_id = demo.organisation_id
  );

UPDATE demo_chats AS demo
SET conversation_id = (
    SELECT MIN(chat.id) FROM conversations AS chat
    WHERE chat.organisation_id = demo.organisation_id AND chat.kind = demo.kind AND chat.name = demo.name
)
WHERE demo.conversation_id IS NULL;

INSERT INTO conversation_members (conversation_id, user_id)
SELECT demo.conversation_id, account.id
FROM demo_chats AS demo
JOIN JSON_TABLE(demo.member_names, '$[*]' COLUMNS (username VARCHAR(32) PATH '$')) AS seed_member
JOIN users AS account ON account.username = seed_member.username AND account.organisation_id = demo.organisation_id
WHERE demo.conversation_id IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM conversation_members WHERE conversation_id = demo.conversation_id AND user_id = account.id
);

INSERT INTO messages (conversation_id, sender_id, body, created_at)
SELECT demo.conversation_id, sender.id, entry.body, @seed_time - entry.age_seconds
FROM demo_chats AS demo
JOIN JSON_TABLE(demo.message_rows, '$[*]' COLUMNS (
    author VARCHAR(32) PATH '$[0]', body VARCHAR(500) PATH '$[1]', age_seconds INT PATH '$[2]'
)) AS entry
JOIN users AS sender ON sender.username = entry.author AND sender.organisation_id = demo.organisation_id
JOIN conversation_members AS membership ON membership.conversation_id = demo.conversation_id
    AND membership.user_id = sender.id
WHERE NOT EXISTS (
    SELECT 1 FROM messages
    WHERE conversation_id = demo.conversation_id AND sender_id = sender.id AND body = entry.body
)
ORDER BY entry.age_seconds DESC, demo.conversation_id;

INSERT INTO stored_files (
    conversation_id, message_id, owner_user_id, uploaded_by_user_id, storage_key,
    original_filename, content_type, size_bytes, is_confidential, created_at
)
SELECT
    message.conversation_id, message.id, NULL, message.sender_id, '00000000000000000000000000000004',
    'harbour-desk-checklist.txt', 'text/plain', 69, FALSE, message.created_at
FROM messages AS message
JOIN demo_chats AS demo ON demo.conversation_id = message.conversation_id
JOIN users AS account ON account.id = message.sender_id AND account.username = 'amina.yusuf'
WHERE demo.organisation_id = @org_c_id AND demo.name = 'Harbour Service Desk'
  AND message.body = 'Here is the updated opening checklist for the service desk.'
  AND NOT EXISTS (SELECT 1 FROM stored_files WHERE storage_key = '00000000000000000000000000000004')
ORDER BY message.id LIMIT 1;

INSERT INTO message_reports (message_id, reporter_id, reason, created_at, review_status)
SELECT message.id, reporter.id, review.reason, message.created_at + 120, 'open'
FROM (
    SELECT @org_b_id AS organisation_id, 'Vanguard Matter Operations' AS chat_name, 'elena.rossi' AS reporter,
        'I received a request for the entire intake folder from an unfamiliar vendor account. Has anyone approved this?' AS body,
        'Verify the vendor and confirm the requested scope with the matter owner.' AS reason
    UNION ALL
    SELECT @org_c_id, 'Harbour Service Desk', 'amina.yusuf',
        'There is a contractor request for admin access to the desk portal. I cannot find a corresponding service ticket.',
        'The access request has no matching ticket. Please verify the request with IT.'
) AS review
JOIN demo_chats AS demo ON demo.organisation_id = review.organisation_id AND demo.name = review.chat_name
JOIN messages AS message ON message.conversation_id = demo.conversation_id AND message.body = review.body
JOIN users AS reporter ON reporter.organisation_id = demo.organisation_id AND reporter.username = review.reporter
JOIN conversation_members AS membership ON membership.conversation_id = demo.conversation_id
    AND membership.user_id = reporter.id
WHERE NOT EXISTS (
    SELECT 1 FROM message_reports WHERE message_id = message.id AND reporter_id = reporter.id
);

INSERT INTO audit_events (organisation_id, event_type, actor_user_id, source_ip, details, occurred_at)
SELECT demo.organisation_id, 'message_reported', report.reporter_id, '127.0.0.1',
    CONCAT('Message ', report.message_id, ' reported.'), report.created_at
FROM message_reports AS report
JOIN messages AS message ON message.id = report.message_id
JOIN demo_chats AS demo ON demo.conversation_id = message.conversation_id
WHERE demo.organisation_id IN (@org_b_id, @org_c_id)
  AND report.reason IN (
      'Verify the vendor and confirm the requested scope with the matter owner.',
      'The access request has no matching ticket. Please verify the request with IT.'
  )
  AND NOT EXISTS (
      SELECT 1 FROM audit_events
      WHERE organisation_id = demo.organisation_id AND event_type = 'message_reported'
        AND actor_user_id = report.reporter_id AND details = CONCAT('Message ', report.message_id, ' reported.')
  );

DROP TEMPORARY TABLE demo_chats;

-- Bind the demo accounts to their documented email addresses on fresh and existing volumes.
UPDATE users
SET email = CONCAT(username, '@northbridge.test')
WHERE email IS NULL AND organisation_id = @org_a_id
    AND username IN ('daniel.reed', 'hannah.chen', 'priya.nair', 'marcus.patel', 'claire.bennett', 'oliver.ward');

UPDATE users
SET email = CONCAT(username, '@vanguard.test')
WHERE email IS NULL AND organisation_id = @org_b_id
    AND username IN ('elena.rossi', 'maya.desai', 'james.okafor', 'sofia.martin', 'david.kim');

UPDATE users
SET email = CONCAT(username, '@harbour.test')
WHERE email IS NULL AND organisation_id = @org_c_id
    AND username IN ('amina.yusuf', 'leo.brooks', 'nina.shah', 'sam.irvine', 'rachel.tan');
