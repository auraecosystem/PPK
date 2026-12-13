# PPK Core Alpha API (0.1.0)

This document describes the first executable PPK service slice. The API is an
early public-record registry, not a complete knowledge platform or a truth
verification service.

## Run locally

Use Python 3.12 or newer.

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements-dev.txt
    uvicorn backend.ppk_api.main:app --reload

The service creates a local SQLite database at ppk.sqlite3 by default. Set
PPK_DATABASE_PATH to choose another location. Interactive OpenAPI documentation
is available at /docs and the machine-readable contract at /openapi.json.

## Endpoints

- GET /health — liveness check.
- POST /v1/knowledge — validate and create a public knowledge record.
- GET /v1/knowledge — list records; supports limit, offset, and domain.
- GET /v1/knowledge/{id} — retrieve a record. The identifier is a path value.
- PUT /v1/knowledge/{id}?expected_revision=N — create a new immutable revision.
- GET /v1/knowledge/{id}/revisions — inspect the revision history.

The create response starts at revision 1. Updates require the current revision
number. A stale update receives HTTP 409 instead of overwriting newer work.
The response ETag reflects the current revision.

## Scope and security boundaries

Core Alpha accepts public records only. Restricted and private visibility values
are rejected because authentication, authorization, and private workspaces are
not implemented. Do not place confidential, personal, regulated, or otherwise
sensitive material in this service.

Every submitted record is checked against schemas/knowledge.schema.json,
including JSON Schema date-time and URI formats. The record's verification state
is stored as supplied; PPK does not infer truth from popularity, AI confidence,
or the presence of a source. AI-assisted review and evidence adjudication
are not implemented in this release.

SQLite is suitable for local development and early contract testing. A managed
PostgreSQL deployment, authentication, rate limiting, moderation, backups,
migration management, and operational monitoring are required before a
production public launch.
