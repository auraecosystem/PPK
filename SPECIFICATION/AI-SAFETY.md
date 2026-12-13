# PPK AI Safety and Intelligence Specification

**Specification:** PPK-AI-001  
**Status:** Draft

## Design objective

PPK Intelligence assists discovery and research while keeping sources, uncertainty, and human accountability visible.

## Capabilities

- Semantic and lexical search.
- Source-grounded question answering.
- Summaries and cross-record synthesis.
- Research planning and notebook assistance.
- Classification suggestions.
- Relationship suggestions for human review.
- Evidence comparison and possible contradiction detection.

## Mandatory constraints

1. Retrieved sources must be distinguishable from model-generated text.
2. Factual answers must cite the records and source passages that support them.
3. The system must disclose missing evidence and uncertainty.
4. AI suggestions must not silently modify canonical records.
5. AI cannot grant verification status or impersonate a human reviewer.
6. Generated content must be labeled and retain model/provider metadata where appropriate.
7. Retrieval must enforce record visibility and user permissions.
8. Prompt injection in retrieved documents must be treated as untrusted content, not executable instructions.
9. Personal, confidential, copyrighted, or restricted content must not be exposed through retrieval.
10. Evaluation must measure citation correctness, groundedness, refusal behavior, and retrieval quality.

## Answer contract

An AI answer should include a concise response, supporting PPK record identifiers, source references, relevant evidence excerpts or locations, limitations, and a clear distinction between established information and inference.

## Provider neutrality

Model providers must be accessed through adapters. PPK record formats must not depend on a proprietary model API. Model choice, data retention, and training policies must be documented before production use.
