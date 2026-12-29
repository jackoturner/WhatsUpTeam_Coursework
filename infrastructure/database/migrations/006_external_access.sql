CREATE TABLE IF NOT EXISTS external_policies (
    organisation_id INT NOT NULL PRIMARY KEY,
    mode VARCHAR(16) NOT NULL,
    trusted_organisation_ids JSON NOT NULL,
    CONSTRAINT ck_external_policy_mode CHECK (mode IN ('disabled', 'trusted', 'registered')),
    FOREIGN KEY (organisation_id) REFERENCES organisations (id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS external_closures (
    thread_id INT NOT NULL PRIMARY KEY,
    status VARCHAR(16) NOT NULL,
    CONSTRAINT ck_external_closure_status CHECK (status IN ('cancelled', 'revoked', 'blocked')),
    FOREIGN KEY (thread_id) REFERENCES external_threads (id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
