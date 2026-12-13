# PPK Core Alpha API (0.2.0)

This release adds an evidence-source registry and basic lexical discovery to
the versioned public knowledge API. It remains an early development service,
not a complete knowledge platform or a truth-verification system.

## Run locally

Use Python 3.12 or newer.

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements-dev.txt
    uvicorn backend.ppk_api.main:app --reload

The service creates a local SQLite database at ppk.sqlite3 by default. Set
PPK_DATABASE_PATH to choose another location. Interactive OpenAPI documentation
is available at /docs and the machine-readable contract at /openapi.json.

## Knowledge endpoints

- GET /health — service health and API version.
- POST /v1/knowledge — validate and create a public knowledge record.
- GET /v1/knowledge — list records; supports limit, offset, and domain.
- GET /v1/knowledge/{id} — retrieve a record.
- PUT /v1/knowledge/{id}?expected_revision=N — create a new immutable revision.
- GET /v1/knowledge/{id}/revisions — inspect the revision history.

## Evidence-source endpoints

- POST /v1/sources — register a source with a persistent ppk:source/... ID.
- GET /v1/sources — list sources; supports limit, offset, and type.
- GET /v1/sources/{id} — retrieve source metadata.
- PUT /v1/sources/{id}?expected_revision=N — revise source metadata.
- GET /v1/sources/{id}/revisions — inspect source revision history.

Source metadata supports a type, title, HTTP(S) URL, DOI, publisher, publication
date, access date, and license. The registry records metadata; it does not
download, archive, independently authenticate, or certify the referenced work.
Source IDs are stable and cannot be changed during updates.

## Discovery endpoint

- GET /v1/search?q=... — lexical search across public record titles,
  descriptions, domains, and tags.
- Optional filters: domain and type.
- Pagination: limit (1–100) and offset.

The current search mode is case-insensitive substring matching. It is not
stemming, relevance-ranked full-text search, semantic retrieval, or AI search.
The response identifies its mode explicitly so clients do not overstate the
capability.

## Revision and concurrency behavior

The create response starts at revision 1. Updates require the current revision
number. A stale update receives HTTP 409 instead of overwriting newer work.
Responses include an ETag reflecting the current revision. Source metadata and
knowledge records maintain separate revision histories.

## Scope and security boundaries

Core Alpha accepts public records only. Restricted and private visibility values
are rejected because authentication, authorization, and private workspaces are
not implemented. Do not place confidential, personal, regulated, or otherwise
sensitive material in this service.

Knowledge records are checked against schemas/knowledge.schema.json, including
JSON Schema date-time and URI formats. Evidence-source metadata is checked for
required fields, identifier shape, source type, and safe HTTP(S) URL scheme.
The API does not fetch user-supplied URLs.

Verification status is stored as declared; it is not a guarantee of truth.
AI-assisted review, source authentication, moderation, and evidence adjudication
are not implemented.

SQLite is suitable for local development and early contract testing. A managed
PostgreSQL deployment, authentication, authorization, rate limiting, abuse
controls, backups, migration management, and operational monitoring are
required before a production public launch.
