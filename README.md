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

PPK is in its **foundation / specification stage**. The architecture and schemas are proposals under active development; production services, public datasets, AI capabilities, and verification workflows must not be assumed to exist until implemented and tested.

## Repository map

- `docs/Buildup.mkdn` — original foundational project buildup.
- `SPECIFICATION/` — normative and explanatory system specifications.
- `schemas/` — machine-readable data contracts.
- `tests/` — schema and contract validation.
- `ROADMAP.md` — phased delivery plan.
- `.github/workflows/` — continuous integration.

## Start here

1. Read [the core specification](SPECIFICATION/PPK-CORE-001.md).
2. Review [the architecture](SPECIFICATION/ARCHITECTURE.md).
3. Understand the [knowledge object model](SPECIFICATION/KNOWLEDGE-MODEL.md).
4. Review [contribution guidance](CONTRIBUTING.md).
5. Check the [roadmap](ROADMAP.md).

## Initial development scope

The first milestone, **PPK Core Alpha 0.1.0**, focuses on stable foundations:

- A versioned universal knowledge record schema.
- Persistent identifier conventions.
- Provenance and evidence data structures.
- Explicit verification states.
- Automated schema validation in CI.
- Documentation and contribution governance.

A backend, database, public explorer, notebook execution environment, and AI retrieval service are subsequent milestones.

## Contributing

Contributions are welcome through issues and pull requests. Please read [CONTRIBUTING.md](CONTRIBUTING.md), follow the code of conduct, and never submit private, confidential, unlawfully copied, or unsafe material.

## Governance and licensing

Project governance and licensing decisions are documented separately. Each knowledge item must declare its own license and retain third-party attribution. Do not assume that public accessibility means public-domain status.

## Acknowledgements

PPK is an Aura Ecosystem initiative. Its specifications are designed to remain interoperable with external research, education, archival, and AI systems.
