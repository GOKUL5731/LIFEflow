# DATA_MODEL

Core tables in the V1 foundation:

- `users`
- `sources`
- `documents`
- `document_versions`
- `expenses`
- `assets`
- `warranties`
- `obligations`
- `tasks`
- `reminders`
- `events`
- `memories`
- `action_candidates`
- `requirements`
- `task_dependencies`
- `conflicts`
- `audit_logs`
- `evidence`
- `relationships`
- `lifecycle_events`

Implemented links:

- `Source -> Asset` through `CREATED_FROM`
- `Expense -> Asset` through `PURCHASED_ASSET`
- `Evidence -> Task` through `SUPPORTS_COMPLETION`
- `Source -> Task` through `CREATED_TASK`

V1.2 action pipeline:

- `Source`: stores the shared text provenance and content hash.
- `ActionCandidate`: normalized, confidence-scored interpretation awaiting confirmation.
- `Conflict`: captures conflicting deadlines or values without overwriting existing data.
- `Requirement`: stores required items attached to confirmed tasks/events.
- `AuditLog`: records candidate creation, confirmation/rejection, reminder updates, and conflict resolution.
- `Reminder`: stores durable schedules and delivery status.

Every critical record includes provenance fields where applicable:

- `source_id`
- `confidence`
- `processing_method`
- `processing_version`
- `created_at`
- `updated_at`

Files include SHA-256 hashes and immutable stored paths.
