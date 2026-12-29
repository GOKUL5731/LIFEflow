-- LIFEflow AI V1.3 privacy-first storage additions.

ALTER TABLE documents ADD COLUMN storage_mode VARCHAR DEFAULT 'LOCAL_ONLY';
ALTER TABLE documents ADD COLUMN local_path VARCHAR;
ALTER TABLE documents ADD COLUMN cloud_provider VARCHAR;
ALTER TABLE documents ADD COLUMN cloud_file_id VARCHAR;
ALTER TABLE documents ADD COLUMN cloud_folder_id VARCHAR;
ALTER TABLE documents ADD COLUMN encrypted BOOLEAN DEFAULT 0;
ALTER TABLE documents ADD COLUMN encryption_version VARCHAR;
ALTER TABLE documents ADD COLUMN sync_status VARCHAR DEFAULT 'LOCAL_ONLY';
ALTER TABLE documents ADD COLUMN last_synced_at DATETIME;
ALTER TABLE documents ADD COLUMN remote_hash VARCHAR;
ALTER TABLE documents ADD COLUMN version INTEGER DEFAULT 1;

CREATE TABLE storage_connections (
    id VARCHAR PRIMARY KEY,
    owner_id VARCHAR NOT NULL,
    provider VARCHAR NOT NULL,
    account_id VARCHAR,
    status VARCHAR NOT NULL,
    connected_at DATETIME,
    last_sync_at DATETIME,
    scopes_json JSON NOT NULL,
    folder_ids_json JSON NOT NULL,
    token_reference VARCHAR,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE storage_policies (
    id VARCHAR PRIMARY KEY,
    owner_id VARCHAR NOT NULL UNIQUE,
    storage_mode VARCHAR NOT NULL,
    selective_sync_json JSON NOT NULL,
    folder_mapping_json JSON NOT NULL,
    encrypt_cloud_backups BOOLEAN NOT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE cloud_files (
    id VARCHAR PRIMARY KEY,
    owner_id VARCHAR NOT NULL,
    document_id VARCHAR NOT NULL,
    provider VARCHAR NOT NULL,
    remote_id VARCHAR,
    remote_path VARCHAR,
    hash VARCHAR,
    version INTEGER NOT NULL,
    last_synced_at DATETIME,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE sync_jobs (
    id VARCHAR PRIMARY KEY,
    owner_id VARCHAR NOT NULL,
    document_id VARCHAR,
    operation VARCHAR NOT NULL,
    provider VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    attempt_count INTEGER NOT NULL,
    last_attempt_at DATETIME,
    error_code VARCHAR,
    error_message TEXT,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE share_links (
    id VARCHAR PRIMARY KEY,
    owner_id VARCHAR NOT NULL,
    document_id VARCHAR NOT NULL,
    token_hash VARCHAR NOT NULL UNIQUE,
    expires_at DATETIME NOT NULL,
    download_allowed BOOLEAN NOT NULL,
    revoked_at DATETIME,
    download_count INTEGER NOT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE encryption_metadata (
    id VARCHAR PRIMARY KEY,
    owner_id VARCHAR NOT NULL,
    document_id VARCHAR NOT NULL,
    algorithm VARCHAR NOT NULL,
    encryption_version VARCHAR NOT NULL,
    nonce_hex VARCHAR NOT NULL,
    ciphertext_hash VARCHAR NOT NULL,
    key_reference VARCHAR NOT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);
