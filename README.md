# PPK — Project Public Knowledge

**An open, AI-integrated knowledge infrastructure for preserving, connecting, examining, and advancing human knowledge.**

PPK is an open, community-driven project to make knowledge discoverable, traceable, reusable, and continuously improvable. It brings together structured knowledge records, research, discoveries, datasets, educational resources, evidence, provenance, and AI-assisted exploration.

> Every knowledge object should have an identity, a history, sources, an evidence trail, and explicit relationships to other knowledge.

## Project vision

PPK combines three goals:

1. **Universal knowledge infrastructure** — a public home for knowledge across disciplines.
2. **Research and discovery network** — a place to document hypotheses, methods, experiments, results, and replication.
3. **Knowledge intelligence** — AI-assisted discovery and synthesis grounded in inspectable sources.

PPK is not a claim that all published material is true. Public availability, popularity, and model confidence are not evidence of correctness.

## Foundational principles

- Open access to public knowledge and transparent contribution pathways.
- Persistent identifiers and versioned records.
- Explicit authorship, attribution, licensing, and provenance.
- Evidence-aware review that preserves uncertainty and disagreement.
- Reproducible research with methods, data, and limitations.
- AI assistance that is labeled, source-grounded, and open to correction.
- Privacy, safety, copyright, and research ethics by design.
- Interoperability through documented schemas and APIs.

## Project status

PPK Core Alpha 0.7.0 adds persistent API credential lifecycle management on top of bearer-token authentication and role-based write access. Authenticated credential subjects are recorded in knowledge provenance events; contributor credentials are bound to registered contributor IDs.

The API supports SQLite for local development and PostgreSQL with versioned SQL migrations. Interactive accounts, OAuth/OIDC, MFA, private workspaces, production operations, semantic search, the public web explorer, notebook execution, graph services, and AI retrieval are not yet implemented.

## Repository map

- `docs/Buildup.mkdn` — original foundational project buildup.
- `SPECIFICATION/` — normative and explanatory system specifications.
- `schemas/` — machine-readable knowledge and contributor data contracts.
- `backend/ppk_api/` — FastAPI service, SQLite/PostgreSQL persistence, and bearer-token authorization.
- `scripts/issue_api_token.py` — local API token issuance helper.
- `tests/` — schema and API contract tests.
- `docs/CORE-ALPHA-API.md` — local setup, endpoints, and current boundaries.
- `docs/CONTRIBUTOR-IDENTITY.md` — contributor identity and attribution contract.
- `ROADMAP.md` — phased delivery plan.
- `.github/workflows/` — continuous integration.

## Run the API locally

Use Python 3.12 or newer:

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements-dev.txt
    uvicorn backend.ppk_api.main:app --reload

The API is served at http://127.0.0.1:8000. OpenAPI documentation is available at /docs. Set PPK_DATABASE_PATH to select a SQLite file, or PPK_DATABASE_URL to use PostgreSQL and apply pending migrations.

## Core Alpha capabilities

- Persistent PPK knowledge identifiers and JSON Schema validation.
- Public record creation, retrieval, listing, and domain filtering.
- Revision snapshots and optimistic concurrency checks.
- Evidence-source registration, retrieval, updates, and revision history.
- Basic case-insensitive lexical search with domain/type filters.
- Provenance, evidence, authorship, licensing, and verification metadata retained in records.
- Versioned contributor identity registry with create, list, retrieve, update, and revision history.
- Runtime validation of evidence source IDs and PPK contributor author IDs against registered records.
- Append-only hash-chained provenance events and an integrity-verification endpoint.
- Role-based bearer authentication with public reads and protected mutations.
- Bearer-token authentication with reader, contributor, curator, and admin roles.
- Public reads, protected writes, and authenticated credential attribution in provenance events.
- Automated schema and API tests in GitHub Actions.

## Start here

1. Read [the core specification](SPECIFICATION/PPK-CORE-001.md).
2. Review [the architecture](SPECIFICATION/ARCHITECTURE.md).
3. Understand the [knowledge object model](SPECIFICATION/KNOWLEDGE-MODEL.md).
4. Read the [Core Alpha API guide](docs/CORE-ALPHA-API.md).
5. Review [contributor identity](docs/CONTRIBUTOR-IDENTITY.md), [contribution guidance](CONTRIBUTING.md), and the [roadmap](ROADMAP.md).

## Contributing

Contributions are welcome through issues and pull requests. Please read [CONTRIBUTING.md](CONTRIBUTING.md), follow the code of conduct, and never submit private, confidential, unlawfully copied, or unsafe material.

## Governance and licensing

Project governance and licensing decisions are documented separately. Each knowledge item must declare its own license and retain third-party attribution. Do not assume that public accessibility means public-domain status.

## Acknowledgements

PPK is an Aura Ecosystem initiative. Its specifications are designed to remain interoperable with external research, education, archival, and AI systems.


## Configure API authentication

Mutation endpoints require bearer credentials. Public read endpoints remain
available without a token. If `PPK_API_TOKENS` is unset or empty, write
operations fail closed with HTTP 503.

Issue a token locally:

    python scripts/issue_api_token.py --subject contributor:alice --role contributor --contributor-id ppk:contributor/alice

The command prints the bearer secret once and a digest-only JSON entry. Store
the plaintext token in a secret manager and configure the JSON entry in the
`PPK_API_TOKENS` environment variable. Never commit plaintext tokens or the
environment variable to the repository. Restart/redeploy after changing the
configuration; removing a digest revokes its token after the new configuration
is loaded.

Roles are hierarchical: `reader` can authenticate and read; `contributor`
can create/update knowledge and evidence sources; `curator` can also create
and update contributor registry records; `admin` has all these permissions.
Contributor credentials must include a registered `ppk:contributor/...` ID
and may only submit knowledge records that attribute that same contributor.
Curator/admin credentials are service/operator credentials and are not proof
of a natural person's identity.

The API stores only SHA-256 token digests in configuration, not plaintext
tokens. Configure expiry timestamps where practical and rotate/revoke tokens
through the deployment secret configuration. This is API-key authentication,
not interactive user accounts, OAuth/OIDC, MFA, or identity verification.


## Manage API credentials (0.7.0)

Administrators can issue, list, revoke, rotate, and inspect lifecycle events for
database-managed API credentials through the `/v1/auth/credentials` endpoints.
Only SHA-256 token digests are persisted. A newly issued or rotated plaintext
token is returned once and cannot be retrieved later. Store it in a secret
manager. Environment-configured bootstrap credentials remain supported and
cannot be revoked through these database-managed endpoints.

- POST /v1/auth/credentials — issue a credential (admin only).
- GET /v1/auth/credentials — list metadata and active/expired/revoked state.
- POST /v1/auth/credentials/{id}/revoke — revoke a managed credential.
- POST /v1/auth/credentials/{id}/rotate — atomically revoke and replace a managed credential.
- GET /v1/auth/credential-events — inspect issuance, revocation, and rotation events.

This remains API-key lifecycle management, not interactive human accounts,
password login, OAuth/OIDC, MFA, or tenant isolation. Do not use this early
development API as a production identity service without operational security
review, rate limiting, monitoring, backup/restore, and deployment hardening.
