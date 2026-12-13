# PPK-CORE-001 — Core Invention Specification

**Status:** Draft  
**Version:** 1.0.0  
**Project:** Project Public Knowledge (PPK)

## 1. Purpose

PPK is an open, AI-integrated knowledge infrastructure for preserving, discovering, connecting, evaluating, and advancing public knowledge. It unifies structured knowledge records, research activity, evidence, provenance, datasets, educational resources, and machine-assisted discovery.

PPK is intended to complement—not silently replace—libraries, scholarly publishers, archives, repositories, and domain-specific databases. It must interoperate with external systems and preserve source attribution.

## 2. Core proposition

A knowledge object should have:

1. A persistent identity.
2. An accountable author or origin.
3. A version and revision history.
4. Sources and evidence appropriate to its type.
5. An explicit epistemic or verification state.
6. Typed relationships to other objects.
7. A declared license and access classification.
8. A documented provenance trail.

## 3. Seven foundational pillars

- **Preservation:** retain records, versions, and relevant historical context.
- **Accessibility:** make public records discoverable and usable.
- **Verification:** expose evidence, review, uncertainty, disagreement, and correction.
- **Interconnection:** connect records through typed, inspectable relationships.
- **Evolution:** preserve revisions and superseded conclusions without erasing history.
- **Intelligence:** support retrieval, explanation, synthesis, and discovery with AI.
- **Reproducibility:** preserve methods, data references, environment details, and limitations.

## 4. Principal subsystems

- Universal Knowledge Identity (UKI): persistent, namespace-scoped identifiers.
- Knowledge Provenance Engine (KPE): origin, derivation, authorship, and revision events.
- Evidence and Verification Engine (EVE): sources, claims, reviews, and verification states.
- Universal Semantic Knowledge Graph (USKG): typed relationships between knowledge objects.
- Knowledge Evolution Engine (KEE): revisions, corrections, disputes, and supersession.
- PPK Intelligence Engine (PIE): source-grounded AI retrieval and synthesis.
- Research Notebook: durable notes, methods, experiments, outputs, and reproducibility metadata.

These are architectural subsystems; naming them does not imply that they are already implemented.

## 5. Knowledge lifecycle

1. A contributor submits a record.
2. PPK validates its structure and assigns or checks an identifier.
3. The contributor supplies sources, authorship, license, and provenance.
4. The record receives an initial state such as `unverified` or `under_review`.
5. Reviewers may add evidence assessments, comments, and review events.
6. The record becomes discoverable according to its visibility and moderation state.
7. Corrections create new versions and preserve prior history.
8. Related records can be connected through typed relationships.
9. AI may assist discovery and synthesis, but cannot grant scientific verification.

## 6. Epistemic integrity

Popularity, number of endorsements, model confidence, and editorial prominence are not substitutes for evidence. PPK must distinguish factual claims, interpretations, hypotheses, opinions, and AI-generated material.

A record may be publicly accessible while unverified or disputed. Verification labels describe the current assessment of evidence; they are not guarantees of eternal truth.

## 7. Openness and safeguards

Public reading and contribution should be broadly accessible. Publication must still respect privacy, copyright, licenses, research ethics, personal safety, and applicable law. Restricted or confidential research belongs in access-controlled systems, not the public knowledge layer.

## 8. Initial implementation boundary

PPK Core Alpha begins with schemas, identifier rules, provenance and evidence contracts, tests, and API specifications. Database persistence, a web portal, notebook execution, semantic search, and AI services are later deliverables.

## 9. Conformance

An implementation claiming PPK Core conformance must document supported schema versions, preserve identifiers and attribution, expose record revisions, represent evidence and verification state without conflation, and pass the relevant contract tests.
