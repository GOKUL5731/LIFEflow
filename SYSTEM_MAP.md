# SYSTEM_MAP

## Repository State

The workspace was empty at project start. No reusable modules, broken components, or disconnected code were present.

## Current Foundation

```text
backend/app
├── api              REST route modules
├── auth             password hashing and token helpers
├── capture          upload/share/voice ingestion orchestration
├── common           errors, logging, lifecycle enums
├── database         SQLAlchemy engine/session/base
├── documents        document models and storage-backed processing
├── evidence         evidence matching and verification
├── extraction       deterministic structured extraction fallbacks
├── finance          expense, asset, warranty creation and summaries
├── graph            personal evidence graph relationships
├── models           relational data model
├── share            action candidates, duplicate/conflict checks, confirmation
├── search           lexical search now, vector adapter later
├── storage          filesystem storage and hashing
├── tasks            task lifecycle and reminders
└── temporal         date/time normalization
```

## Service Boundaries

- UI/client: calls REST APIs only; no direct DB/file access.
- API/backend: validates requests, authorizes access, returns consistent errors.
- AI/ML inference: provider abstractions; never claim model output when a provider is unavailable.
- Database: relational truth for records, statuses, provenance, and relationships.
- File storage: original files preserved by content hash; enhanced/OCR artifacts are separate versions.
- Finance/asset/warranty: deterministic purchase extraction can create linked expenses, assets, and warranties when evidence is explicit.
- Search/indexing: lexical baseline with a future vector adapter.
- Notifications/reminders: persisted reminder schedules; delivery worker can be added without changing task APIs.
- Share-to-Remember: analysis persists `ActionCandidate` records first; confirmation creates tasks/events/obligations/reminders.
- Temporal reasoning: deterministic timezone-aware parser for relative dates, weekdays, recurrences, and dependent reminders.
- Evidence/lifecycle engine: matches new evidence to obligations/tasks and records explicit transitions.
- Security/privacy: password hashing, sensitive log avoidance, file validation hooks.
- Observability/testing: health/readiness, structured operation logs, unit/integration tests.

## Central Lifecycle

1. Capture accepts upload, share, or voice text.
2. Understand performs modality detection and available OCR/text extraction.
3. Extract builds structured candidates with method and confidence.
4. Connect creates relationships between documents, expenses, assets, warranties, obligations, and evidence.
5. Remember persists immutable source references and hashes.
6. Act proposes `ActionCandidate` records and waits for user confirmation.
7. Evidence matches subsequent records to pending obligations.
8. Verify updates lifecycle state only with adequate confidence or user confirmation.
9. Next Action reports missing, blocked, due, expiring, and contradictory items.

## Known Limitations

- OCR provider is an abstraction with deterministic text fallback; PaddleOCR is not bundled yet.
- Speech-to-text provider is an abstraction; Whisper is not bundled yet.
- Semantic search starts with lexical scoring; pgvector/FAISS integration is planned.
- Mobile Flutter client is not scaffolded yet.
- Document OCR is still not configured; text-only share intake handles deterministic purchase/task extraction.
- Notification delivery is not implemented; reminder schedules persist with `SCHEDULED`, `SENT`, `FAILED`, or `CANCELLED` status.
