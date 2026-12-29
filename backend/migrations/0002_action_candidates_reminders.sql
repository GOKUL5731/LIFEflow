-- LIFEflow AI V1.2 schema additions.
-- The development app applies equivalent SQLite-safe startup migrations for
-- existing local databases. New tables are also created by SQLAlchemy metadata.

ALTER TABLE users ADD COLUMN timezone VARCHAR DEFAULT 'Asia/Calcutta';

ALTER TABLE reminders ADD COLUMN event_id VARCHAR;
ALTER TABLE reminders ADD COLUMN status VARCHAR DEFAULT 'SCHEDULED';
ALTER TABLE reminders ADD COLUMN failure_reason TEXT;
ALTER TABLE reminders ADD COLUMN retryable BOOLEAN DEFAULT 0;
ALTER TABLE reminders ADD COLUMN retry_count INTEGER DEFAULT 0;
ALTER TABLE reminders ADD COLUMN dependency_type VARCHAR;
ALTER TABLE reminders ADD COLUMN dependency_id VARCHAR;
ALTER TABLE reminders ADD COLUMN offset_days INTEGER;

CREATE TABLE action_candidates (
    id VARCHAR PRIMARY KEY,
    owner_id VARCHAR NOT NULL,
    intent VARCHAR NOT NULL,
    title VARCHAR NOT NULL,
    description TEXT NOT NULL,
    due_at DATETIME,
    start_at DATETIME,
    end_at DATETIME,
    recurrence VARCHAR,
    priority VARCHAR NOT NULL,
    requirements_json JSON NOT NULL,
    entities_json JSON NOT NULL,
    source_id VARCHAR NOT NULL,
    confidence FLOAT NOT NULL,
    confidence_json JSON NOT NULL,
    ambiguities_json JSON NOT NULL,
    duplicate_candidates_json JSON NOT NULL,
    conflict_ids_json JSON NOT NULL,
    status VARCHAR NOT NULL,
    extraction_version VARCHAR NOT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE requirements (
    id VARCHAR PRIMARY KEY,
    owner_id VARCHAR NOT NULL,
    text VARCHAR NOT NULL,
    task_id VARCHAR,
    event_id VARCHAR,
    source_id VARCHAR,
    confidence FLOAT NOT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE task_dependencies (
    id VARCHAR PRIMARY KEY,
    owner_id VARCHAR NOT NULL,
    predecessor_task_id VARCHAR NOT NULL,
    successor_task_id VARCHAR NOT NULL,
    dependency_type VARCHAR NOT NULL,
    source_id VARCHAR,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE conflicts (
    id VARCHAR PRIMARY KEY,
    owner_id VARCHAR NOT NULL,
    conflict_type VARCHAR NOT NULL,
    object_type VARCHAR NOT NULL,
    object_id VARCHAR,
    existing_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    source_id VARCHAR,
    severity VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    resolution TEXT,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE audit_logs (
    id VARCHAR PRIMARY KEY,
    owner_id VARCHAR NOT NULL,
    action VARCHAR NOT NULL,
    object_type VARCHAR NOT NULL,
    object_id VARCHAR,
    source_id VARCHAR,
    old_value_json JSON NOT NULL,
    new_value_json JSON NOT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

