CREATE TABLE IF NOT EXISTS organisation_applications (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    organisation_name VARCHAR(100) NOT NULL,
    email VARCHAR(254) NOT NULL UNIQUE,
    business_address VARCHAR(255) NOT NULL,
    registry_jurisdiction VARCHAR(100) NOT NULL,
    registry_number VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL,
    token_hash VARCHAR(64) NULL UNIQUE,
    token_expires_at BIGINT NULL,
    expires_at BIGINT NULL,
    verified_business_key VARCHAR(64) NULL UNIQUE,
    registry_reference VARCHAR(100) NULL,
    authority_reference VARCHAR(100) NULL,
    organisation_id INT NULL,
    FOREIGN KEY (organisation_id) REFERENCES organisations (id) ON DELETE RESTRICT
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
