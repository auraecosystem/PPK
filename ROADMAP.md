# PPK Roadmap

This roadmap describes intended work. A phase is complete only when its acceptance criteria are implemented, tested, documented, and reviewed.

## Phase 0 — Specification and governance

- [x] Establish project vision and foundational principles.
- [x] Publish initial architecture and knowledge-model specifications.
- [x] Define provenance, evidence, verification, and AI safety principles.
- [ ] Ratify governance and licensing policy with community input.
- [ ] Establish contributor and maintainer responsibilities.

## Phase 1 — PPK Core Alpha 0.1.0

**Goal:** A reliable, versioned knowledge-record foundation.

- [x] Publish the initial JSON Schema for knowledge records.
- [ ] Add representative valid and invalid fixtures.
- [x] Add schema-validation tests and continuous integration.
- [ ] Implement collision-resistant identifier generation (IDs are currently supplied by clients and validated).
- [x] Implement immutable revision snapshots and optimistic concurrency checks.
- [x] Preserve provenance, evidence, and relationship metadata in validated records.
- [x] Publish API contracts for create, read, update, and history operations.

**Exit criteria:** Initial schema and API contracts are tested; updates preserve revision history. Server-side identifier generation, richer evidence-reference integrity, and formal provenance event signing remain future work.

## Phase 2 — Evidence and discovery API (Core Alpha 0.2.0)

**Goal:** Make source metadata independently addressable and make public records discoverable.

- [x] Register, retrieve, list, and revise evidence-source metadata.
- [x] Preserve source revision history and reject stale updates.
- [x] Provide basic lexical search with domain and type filters.
- [x] Document search semantics and current limitations.
- [x] Link source registry IDs to evidence entries with runtime referential integrity.
- [ ] Add full-text indexing and relevance ranking.
- [ ] Add authentication, authorization, abuse controls, and rate limiting.
- [x] Add a PostgreSQL persistence adapter and versioned SQL migrations.
- [ ] Add managed migration operations, backups, restore drills, and production monitoring.

**Exit criteria:** Public source metadata can be inspected and revised; public knowledge can be found with documented lexical search. Production deployment and trust controls are not implied by this development milestone.

## Phase 2.1 — Contributor identity contract

**Goal:** Establish stable, portable contributor attribution before implementing account security.

- [x] Publish a JSON Schema for PPK contributor identities.
- [x] Define stable `ppk:contributor/...` identifiers and author-record usage.
- [x] Document identity, privacy, and verification boundaries.
- [x] Add automated valid/invalid contributor schema tests.
- [x] Implement contributor persistence and revision history.
- [x] Validate contributor identities referenced by knowledge authors against the registry.\n- [x] Include declared author claims in append-only knowledge provenance events.
- [ ] Extend event coverage to source/contributor changes, reviews, and moderation.
- [ ] Add consent-based identity verification and account authentication.

**Exit criteria:** The identity data contract is validated and documented. This increment does not claim authenticated accounts or verified identity ownership.

**Runtime trust increment (Core Alpha 0.3.0):** Contributor identities are persisted with revision history. Knowledge creation and updates reject unknown `ppk:source/...` evidence references and unknown `ppk:contributor/...` author identifiers. The API still does not authenticate users or verify ownership of external identifiers.\n\n## Phase 3 — Public knowledge portal

- Knowledge submission and review interface.
- Search, filtering, and knowledge detail pages.
- Public contributor profiles and attribution.
- Accessible, responsive web experience.
- Moderation, abuse reporting, and correction workflow.

**Exit criteria:** A visitor can discover a record, inspect its sources and revisions, understand its verification state, and submit a correction.

## Phase 4 — Research infrastructure

- Research projects, notebooks, methods, and experiment records.
- Dataset metadata, licensing, and checksums.
- Citation management and reproducibility packages.
- Safe attachment and media handling.
- Export to portable formats.

**Exit criteria:** A research record can be reproduced from documented methods and permitted data, subject to stated limitations.

## Phase 5 — Knowledge intelligence

- Hybrid lexical and semantic retrieval.
- Retrieval-augmented answers with source-level citations.
- Knowledge graph exploration.
- Cross-domain synthesis and contradiction surfacing.
- Evaluation datasets and hallucination / citation-quality tests.

**Exit criteria:** AI outputs identify supporting records, distinguish evidence from inference, and disclose gaps and uncertainty.

## Phase 6 — Interoperable ecosystem

- Stable public API and SDKs.
- Import/export adapters and federation protocols.
- Multilingual access and accessibility improvements.
- External institutional and research integrations.
- Durable archival, backup, and migration strategy.

**Exit criteria:** Independent systems can exchange PPK records without losing identifiers, attribution, licenses, provenance, or version history.

## Release discipline

- Use semantic versioning for software and versioned identifiers for specifications.
- Mark proposed, experimental, and implemented capabilities distinctly.
- Do not describe a milestone as complete without evidence from tests or a reviewed release.
- Preserve backward compatibility or document migration paths.


## Phase 2.2 — Provenance event ledger (Core Alpha 0.4.0)

**Goal:** Make knowledge lifecycle changes inspectable and provide a verifiable event-chain integrity check.

- [x] Append system-generated events atomically with knowledge creation and revision.
- [x] Include canonical payload digests, sequence numbers, timestamps, subject revisions, and previous-event hashes.
- [x] Expose read-only event listing and chain verification endpoints.
- [x] Mark legacy actor claims unverified and distinguish authenticated credential actors.
- [ ] Add signed events and externally anchored checkpoints.
- [ ] Extend coverage to source/contributor changes, reviews, moderation, and administrative actions.
- [x] Add authenticated API credential actor attribution and write authorization.

**Exit criteria:** Knowledge writes create an inspectable hash chain; verification detects modified event content or broken ordering. This does not provide non-repudiation or protection from a privileged database operator.


## Phase 2.3 — PostgreSQL persistence (Core Alpha 0.5.0)

**Goal:** Provide a relational persistence option beyond local SQLite and establish repeatable schema evolution.

- [x] Add PostgreSQL connection support through `PPK_DATABASE_URL`.
- [x] Add versioned, transactional SQL migrations and migration history.
- [x] Preserve SQLite as the default local-development backend.
- [x] Add PostgreSQL 16 CI integration coverage for migration idempotency, record lifecycle, and provenance verification.
- [ ] Add connection pooling and operational health checks.
- [ ] Add automated backup, restore, and migration rollback procedures.
- [x] Add authentication and authorization for public write operations.
- [ ] Add tenant isolation before private data is accepted.

**Exit criteria:** The same public knowledge API can run against SQLite or PostgreSQL, and PostgreSQL schema migrations are applied once and verified in CI. This is not a production-launch approval.


## Phase 2.4 — Authentication and role-based access (Core Alpha 0.6.0)

**Goal:** Protect mutation endpoints with scoped, revocable bearer credentials and bind contributor writes to registered attribution identities.

- [x] Add digest-only API token configuration with optional expiry.
- [x] Define reader, contributor, curator, and admin roles.
- [x] Keep public read endpoints accessible without credentials.
- [x] Fail closed for write operations when credentials are not configured.
- [x] Require contributor-or-higher credentials for knowledge and source mutations.
- [x] Require curator-or-higher credentials for contributor registry mutations.
- [x] Bind contributor-role knowledge writes to the token's registered contributor identity.
- [x] Include authenticated credential subject and role in knowledge provenance events.
- [x] Add persistent API credential issue, list, revoke, rotate, and lifecycle event endpoints.\n- [ ] Add interactive login, MFA, OAuth/OIDC, and self-service human account management.
- [ ] Add rate limiting, abuse monitoring, and operational secret rotation automation.

**Exit criteria:** Anonymous reads remain public; writes require valid bearer credentials with sufficient role; contributor credentials cannot attribute knowledge to a different PPK contributor ID. This milestone does not implement human identity proof or full user accounts.


## Phase 2.5 — Persistent API credential lifecycle (Core Alpha 0.7.0)

**Goal:** Manage bearer credentials without requiring an environment redeploy for every issue, rotation, or revocation.

- [x] Persist credential digests and metadata in SQLite and PostgreSQL.
- [x] Issue credentials with one-time plaintext disclosure.
- [x] List credential metadata without exposing digests or secrets.
- [x] Revoke managed credentials and enforce revocation on the next request.
- [x] Rotate credentials atomically while preserving subject and role.
- [x] Record append-only credential lifecycle events.
- [x] Preserve environment-configured credentials as bootstrap credentials.
- [ ] Add rate limiting, alerting, and automated secret-manager integration.
- [ ] Add interactive human accounts, MFA, OAuth/OIDC, and tenant isolation.

**Exit criteria:** Admins can issue, inspect, revoke, and rotate managed API credentials; only digests persist; revoked credentials fail authentication; lifecycle actions are auditable. This is not an interactive account system or production-launch approval.
