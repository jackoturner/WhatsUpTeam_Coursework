CREATE TABLE IF NOT EXISTS group_membership_requests (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    conversation_id INT NOT NULL,
    user_id INT NOT NULL,
    requested_by_user_id INT NOT NULL,
    CONSTRAINT uq_group_membership_request_target UNIQUE (conversation_id, user_id),
    CONSTRAINT fk_group_membership_request_group
        FOREIGN KEY (conversation_id) REFERENCES conversations (id) ON DELETE CASCADE,
    CONSTRAINT fk_group_membership_request_target
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT fk_group_membership_request_requester
        FOREIGN KEY (requested_by_user_id) REFERENCES users (id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
