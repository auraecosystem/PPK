# PPK Knowledge Object Model

**Specification:** PPK-KOS-001  
**Status:** Draft

## Object model

A PPK knowledge object is a versioned, attributable record. The initial machine-readable contract is `schemas/knowledge.schema.json`.

Core fields:

- `id`: persistent PPK identifier.
- `type`: controlled object type.
- `title` and `description`: human-readable identity and summary.
- `domain`: one or more subject classifications.
- `authors`: attributable people or organizations.
- `created_at` and `version`: record creation time and content version.
- `sources`: cited or originating resources.
- `evidence`: evidence objects or references.
- `relationships`: typed links to other records.
- `verification`: current assessment and review history.
- `provenance`: origin and derivation metadata.
- `license`: explicit content licensing.
- `visibility`: public or restricted access classification.

## Identity rules

Identifiers use the `ppk:` scheme and a stable namespace/path. An identifier must not encode mutable titles or display names. Renaming a record does not change its identity. Identifier allocation must be collision-resistant and enforce uniqueness in persistent storage.

## Version rules

A change to meaningful record content creates a new immutable revision. Corrections must not erase previous versions. A record may point to a superseding or correcting record, while retaining its own identity and history.

## Relationship rules

Relationships are typed and directed. Implementations should define inverse relationships where meaningful and validate target existence. Examples include `supports`, `contradicts`, `derived_from`, `replicates`, `supersedes`, `cites`, and `related_to`.

## Extensibility

The schema is intentionally versioned. New fields and controlled values require compatibility review, fixture updates, and documented migration behavior. Unknown extension data must not silently overwrite canonical fields.
