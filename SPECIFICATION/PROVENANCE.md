# PPK Provenance Protocol

**Specification:** PPK-PROV-001  
**Status:** Draft

## Purpose

Provenance records where a knowledge object came from, who contributed or transformed it, which source materials informed it, and how its versions changed.

## Required concepts

- Origin type: original submission, imported record, derived work, or system-generated artifact.
- Actor: attributable person, organization, or clearly labeled automated process.
- Event: creation, revision, import, review, correction, withdrawal, or export.
- Timestamp: machine-readable UTC timestamp.
- Inputs: source identifiers, evidence identifiers, or parent records.
- Output: resulting record identifier and version.
- Attribution and license: retained across transformations where required.

## Integrity requirements

1. Preserve revision history; do not silently rewrite historical events.
2. Distinguish original sources from later commentary and generated summaries.
3. Record imports and transformations.
4. Retain source URLs or persistent identifiers plus access dates where appropriate.
5. Store content checksums for files and reproducibility artifacts.
6. Do not claim that a checksum proves truth, authorship, or legal ownership.

## Privacy

Public provenance must not expose private contact details, credentials, unpublished confidential material, or personal data without a valid basis. Internal audit metadata may require access controls and retention policies.

## Future implementation

The initial system may store append-only event records in PostgreSQL. A distributed ledger or blockchain is not required and must not be claimed unless separately designed, justified, and implemented.
