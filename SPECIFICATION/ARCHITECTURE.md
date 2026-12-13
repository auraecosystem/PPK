# PPK Architecture

**Status:** Draft architecture proposal

## Architectural style

Begin with a modular monolith. Keep domain boundaries explicit and expose stable internal interfaces so components can be extracted into services only when operational scale or independent deployment justifies it.

## Logical layers

| Layer | Responsibilities |
|---|---|
| Experience | Public portal, research workspace, explorer, playground |
| Interface | REST API, OpenAPI contracts, SDKs, import/export |
| Application | Knowledge, research, datasets, notebook, community |
| Intelligence | Retrieval, ranking, synthesis, graph analysis |
| Trust | Identity, provenance, evidence, verification, moderation |
| Data | Relational records, search index, graph projection, object storage |
| Operations | CI, deployment, observability, backups, recovery |

## Proposed initial stack

These are replaceable proposals, not current repository dependencies.

- Web: TypeScript and a React-based framework.
- API: Python and FastAPI.
- Primary store: PostgreSQL.
- Initial graph representation: relational edges in PostgreSQL.
- Search: PostgreSQL full-text search; add vector retrieval when evaluated.
- Files: S3-compatible object storage behind an abstraction.
- Contracts: JSON Schema and OpenAPI.
- Tests: pytest and browser-level tests where applicable.
- Delivery: GitHub Actions and containerized deployment.

## Data flow

A write request is authenticated and authorized, validated against a schema, checked for policy and licensing metadata, then persisted with a provenance/revision event. Search and graph indexes are derived projections and must be rebuildable from authoritative records.

An AI query retrieves permitted records, checks source metadata, composes an answer, and returns citations and limitations. AI output is not itself a verification event.

## Data ownership

The authoritative record store owns canonical record content and revision metadata. Search indexes, embeddings, graph projections, and caches are disposable derived data. Object storage holds larger permitted artifacts; records retain checksums, media types, licenses, and provenance.

## Security boundaries

- Separate public read paths from privileged write and moderation operations.
- Validate and normalize all user-controlled input.
- Never execute submitted notebook code in the API process.
- Treat uploads as untrusted; scan, constrain size/type, and store outside executable paths.
- Apply least privilege to services, credentials, and CI.
- Log security-relevant events without exposing secrets or unnecessary personal data.

## Evolution

Version schemas and APIs. Support migrations and explicit deprecation windows. Use adapters for external AI providers, graph stores, and object storage so provider choices do not become part of the knowledge format.
