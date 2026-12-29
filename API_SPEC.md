# API_SPEC

Base URL: `/`

Implemented foundation endpoints:

- `POST /auth/register`
- `POST /auth/login`
- `POST /capture/upload`
- `POST /capture/share`
- `POST /capture/voice`
- `GET /documents`
- `GET /documents/{id}`
- `GET /documents/{id}/download`
- `GET /expenses`
- `POST /expenses`
- `GET /expenses/summary`
- `GET /assets`
- `POST /assets`
- `GET /assets/{id}`
- `GET /warranties`
- `POST /warranties`
- `GET /tasks`
- `POST /tasks`
- `PATCH /tasks/{id}`
- `GET /reminders`
- `POST /reminders`
- `GET /evidence`
- `POST /evidence`
- `POST /search`
- `POST /assistant/query`
- `GET /dashboard`
- `GET /timeline`
- `GET /health`
- `GET /ready`
- `GET /api/dashboard`
- `GET /api/timeline`
- `POST /api/share/analyze`
- `GET /api/action-candidates/{id}`
- `POST /api/actions/confirm`
- `POST /api/actions/reject`
- `GET /api/reminders`
- `POST /api/reminders`
- `PATCH /api/reminders/{id}?status=SCHEDULED|SENT|FAILED|CANCELLED`
- `DELETE /api/reminders/{id}`
- `GET /api/events`
- `POST /api/events`
- `GET /api/obligations`
- `POST /api/obligations`
- `GET /api/conflicts`
- `POST /api/conflicts/{id}/resolve`
- `POST /api/search`
- `POST /api/assistant/query`

Current deterministic share behavior:

- `/api/share/analyze` creates a persisted `ActionCandidate` only; it does not create a task/reminder.
- `/api/actions/confirm` creates the real task/event/obligation/requirements/reminder records.
- `/api/actions/reject` marks the candidate rejected.
- duplicate and deadline conflict candidates are returned for user review.
- purchase/invoice text with an amount can create an expense.
- purchase text with an asset keyword such as `laptop` can create a linked asset.
- purchase text with explicit warranty duration can create a linked warranty.

Action candidate fields:

```json
{
  "id": "uuid",
  "intent": "TASK",
  "title": "Submit project report",
  "due_at": "2026-08-21T17:00:00",
  "recurrence": null,
  "priority": "HIGH",
  "requirements": ["printed report"],
  "confidence_breakdown": {
    "intent_confidence": 0.88,
    "date_confidence": 0.85,
    "time_confidence": 0.85,
    "requirements_confidence": 0.88
  },
  "ambiguities": [],
  "duplicate_candidates": [],
  "conflict_ids": []
}
```

When OCR, speech, vector search, or LLM providers are unavailable, endpoint responses expose warnings instead of fabricating model output.

Errors use:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable message.",
    "retryable": false
  }
}
```
