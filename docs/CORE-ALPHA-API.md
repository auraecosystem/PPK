# PPK Core Alpha API (0.7.0)

This release adds bearer-token authentication and role-based access to write
operations while retaining public read access. It remains an early development service,
not a complete knowledge platform or a truth-verification system.

## Run locally

Use Python 3.12 or newer.

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements-dev.txt
    uvicorn backend.ppk_api.main:app --reload

The service creates a local SQLite database at ppk.sqlite3 by default. Set
PPK_DATABASE_PATH to choose another location. To use PostgreSQL, set
PPK_DATABASE_URL to a PostgreSQL connection URL; startup applies ordered SQL
migrations from migrations/postgresql/. PostgreSQL support requires psycopg 3. Interactive OpenAPI documentation
is available at /docs and the machine-readable contract at /openapi.json.

## Knowledge endpoints

- GET /health — service health and API version.
- POST /v1/knowledge — validate and create a public knowledge record.
- GET /v1/knowledge — list records; supports limit, offset, and domain.
- GET /v1/knowledge/{id} — retrieve a record.
- PUT /v1/knowledge/{id}?expected_revision=N — create a new immutable revision.
- GET /v1/knowledge/{id}/revisions — inspect the revision history.

Knowledge records are checked against schemas/knowledge.schema.json. If an
evidence entry contains source_ids, every referenced ppk:source/... identifier
must already exist in the source registry. If an author identifier begins with
ppk:contributor/, it must already exist in the contributor registry. Unresolved
references receive HTTP 422 with code unresolved_knowledge_references. Ordinary
external author identifiers that do not use the PPK contributor namespace remain
permitted.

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

## Contributor endpoints

- POST /v1/contributors — register a contributor matching
  schemas/contributor.schema.json.
- GET /v1/contributors — list contributors; supports limit and offset.
- GET /v1/contributors/{id} — retrieve a contributor identity.
- PUT /v1/contributors/{id}?expected_revision=N — revise contributor metadata.
- GET /v1/contributors/{id}/revisions — inspect contributor revision history.

Contributor IDs use the ppk:contributor/... namespace. Contributor records
support people, organizations, AI systems, and unknown attribution identities.
They may include declared external identifiers, affiliations, profile URLs,
and attribution notes. These are public attribution claims, not verified facts.
The public contributor registry does not prove identity ownership or verify
affiliations. Account authentication is separate from these attribution claims.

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
Responses include an ETag reflecting the current revision. Knowledge records,
source metadata, and contributor identities maintain separate revision histories.

## Scope and security boundaries

Core Alpha accepts public records only. Restricted and private visibility values
are rejected because private workspaces and tenant isolation are not implemented.
Do not place confidential, personal, regulated, or otherwise sensitive material
in this service.

The API does not fetch user-supplied URLs. Verification status and contributor
claims are stored as declared; neither is a guarantee of truth or identity.
AI-assisted review, external identity verification, moderation, and evidence
adjudication are not implemented.

SQLite remains suitable for local development. PostgreSQL persistence and a
versioned migration runner are available, with PostgreSQL 16 integration tests
in CI. This is not a production-readiness claim: rate limiting, abuse controls, backups,
secret management, connection pooling, monitoring, restore drills, and deployment
hardening remain required.


## Append-only provenance event ledger

- GET /v1/provenance/events — list system-generated knowledge creation and revision events.
- GET /v1/provenance/verify — recompute the event hash chain and report the first detected integrity failure.

Events contain the knowledge ID and revision, event type, timestamp, canonical
payload SHA-256 digest, declared author claims, and previous-event hash. Events
are appended in the same SQLite transaction as each knowledge write. The HTTP
API does not allow clients to inject events.

New knowledge events record the authenticated API credential subject, role, and
optional contributor ID separately from the author claims in the submitted record.
This authenticates possession of a configured bearer token; it does not prove a
natural person's identity. Historical events created before authentication remain
marked `unverified`. The hash chain detects changed event content and broken
ordering, but is not a digital signature, trusted timestamp, external anchor, or
protection against a privileged operator rewriting the entire database and
recomputing the chain. Coverage is limited to knowledge creation and revision.


## PostgreSQL configuration

Set `PPK_DATABASE_URL` to a PostgreSQL connection URL. PostgreSQL is selected
when this variable is present; otherwise SQLite remains the default. Migrations
are stored in `migrations/postgresql/`, tracked in `schema_migrations`, and
applied transactionally once per migration version. The initial migration
creates knowledge, revision, evidence-source, contributor, and provenance-event
tables and their indexes.

CI starts PostgreSQL 16 and tests migration idempotency, record creation and
revision, and provenance-chain verification. The adapter is intentionally
limited to SQL patterns used by this API, not a general database abstraction.

For deployment, use TLS, least-privilege credentials, backups, and restore tests.
Do not commit database credentials or bearer tokens. Authentication is now
available through configured bearer-token roles; connection pooling, rate limiting,
monitoring, and operational hardening remain future work.


## Authentication and role-based access (0.6.0)

Mutation routes require an HTTP Bearer token. Public GET routes remain public.
When `PPK_API_TOKENS` is empty or absent, mutation routes fail closed with
HTTP 503 (`authentication_not_configured`).

The environment variable is a JSON array of entries with these fields:

- `token_sha256`: lowercase SHA-256 digest of the bearer token.
- `subject`: stable credential subject (for example, `service:ingestion`).
- `role`: `reader`, `contributor`, `curator`, or `admin`.
- `contributor_id`: required for contributor-role credentials.
- `expires_at`: optional timezone-aware ISO-8601 timestamp.

Use `python scripts/issue_api_token.py` to issue a random token and its
digest-only configuration entry. Keep the plaintext token in a secret manager;
do not commit it. Remove a digest from configuration and redeploy to revoke it.

Role permissions:
- reader: authenticated identity inspection; public reads.
- contributor: create/update knowledge records and evidence sources.
- curator: contributor permissions plus create/update contributor registry entries.
- admin: all permissions above.

A contributor credential is tied to a registered `ppk:contributor/...` identity.
Knowledge writes by that role must include that exact identity in the record's
authors list. The provenance ledger records the credential subject, role, and
contributor ID separately from author claims.

This is bearer API-key authentication, not interactive accounts, password
login, OAuth/OIDC, MFA, or proof that the credential subject is a real person.
Curator/admin subjects are trusted service/operator labels supplied by the
deployment configuration. Contributor identity profiles remain attribution
records, not identity verification. Private workspaces and tenant isolation
remain out of scope.


## Persistent credential lifecycle (0.7.0)

The service supports database-managed bearer credentials in addition to
environment-configured bootstrap credentials. Management endpoints require an
admin credential:

- POST /v1/auth/credentials — issue a credential with subject, role,
  optional contributor ID, and optional timezone-aware future expiry.
- GET /v1/auth/credentials — list metadata and lifecycle status. Digests and
  plaintext tokens are never returned.
- POST /v1/auth/credentials/{id}/revoke — revoke an active managed credential.
- POST /v1/auth/credentials/{id}/rotate — atomically revoke and replace a
  managed credential without changing its subject or role.
- GET /v1/auth/credential-events — paginated lifecycle audit events.

The plaintext token is returned only in the successful issue/rotate response.
It cannot be recovered. Environment-configured credentials remain supported
for bootstrap and are not managed by these database endpoints. Rotation is the
recommended way to replace the currently authenticated management credential;
direct self-revocation is rejected.

Credential records store only SHA-256 digests. Lifecycle events record the
credential ID, action, actor subject, time, and non-secret metadata. This is
not a full account system, MFA, OAuth/OIDC, tenant isolation, or a production
security certification.
