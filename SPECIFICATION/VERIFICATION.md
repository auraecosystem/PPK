# PPK Evidence and Verification Protocol

**Specification:** PPK-VER-001  
**Status:** Draft

## Purpose

Represent the evidence and review status of knowledge without implying that publication or community popularity establishes truth.

## Initial states

- `unverified`: no adequate assessment has been completed.
- `under_review`: review is in progress.
- `evidence_supported`: documented evidence supports the stated claim.
- `disputed`: credible conflicting evidence or interpretations exist.
- `established`: strong evidence and relevant domain standards support the claim.
- `superseded`: a newer record or finding has replaced this one for a stated purpose.
- `retracted`: withdrawn with a documented reason.

A status is a contextual assessment, not a universal guarantee. Review should identify the claim, scope, date, domain, evidence, and limitations.

## Evidence records

Where applicable, evidence should include:

- Evidence type and description.
- Source reference and access date.
- Author or responsible organization.
- Method, sample, environment, and limitations.
- Data or artifact reference and checksum.
- Relationship to the claim: supports, contradicts, qualifies, or contextualizes.
- Reviewer assessment and review date.

## Review principles

- Keep reviewer identity and conflicts of interest transparent where safe and appropriate.
- Separate editorial moderation from scientific assessment.
- Preserve dissent and documented corrections.
- Permit appeals and new evidence.
- Do not let AI autonomously promote a record to `established`.
- Do not treat votes, stars, citations, or popularity as direct measures of truth.

## Display requirements

Public interfaces should show the status, last review date, evidence links, known limitations, and correction history. If no review exists, clearly display that the record is unverified.
