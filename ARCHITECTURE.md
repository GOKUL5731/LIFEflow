# Architecture

LIFEflow AI V1 uses a modular FastAPI monolith so data boundaries are clear without prematurely splitting services.

## Runtime

```text
Client
  -> FastAPI routes
  -> domain services
  -> SQLAlchemy models
  -> SQLite/PostgreSQL-compatible database
  -> secure filesystem storage
```

## Design Rules

- Originals are never overwritten.
- Every derived record stores source, confidence, method, and timestamps.
- Consequential actions require user confirmation.
- Processing limitations are returned as warnings.
- Lifecycle transitions are explicit and auditable.

