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
- [ ] Add schema-validation tests and continuous integration.
- [ ] Implement identifier generation and validation.
- [ ] Implement immutable revision events and provenance records.
- [ ] Implement evidence and relationship validation.
- [ ] Publish API contracts for create, read, update, and history operations.

**Exit criteria:** Schema tests pass; identifiers are collision-resistant; updates preserve history; provenance and evidence references are inspectable.

## Phase 2 — Public knowledge portal

- Knowledge submission and review interface.
- Search, filtering, and knowledge detail pages.
- Public contributor profiles and attribution.
- Accessible, responsive web experience.
- Moderation, abuse reporting, and correction workflow.

**Exit criteria:** A visitor can discover a record, inspect its sources and revisions, understand its verification state, and submit a correction.

## Phase 3 — Research infrastructure

- Research projects, notebooks, methods, and experiment records.
- Dataset metadata, licensing, and checksums.
- Citation management and reproducibility packages.
- Safe attachment and media handling.
- Export to portable formats.

**Exit criteria:** A research record can be reproduced from documented methods and permitted data, subject to stated limitations.

## Phase 4 — Knowledge intelligence

- Hybrid lexical and semantic retrieval.
- Retrieval-augmented answers with source-level citations.
- Knowledge graph exploration.
- Cross-domain synthesis and contradiction surfacing.
- Evaluation datasets and hallucination / citation-quality tests.

**Exit criteria:** AI outputs identify supporting records, distinguish evidence from inference, and disclose gaps and uncertainty.

## Phase 5 — Interoperable ecosystem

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
