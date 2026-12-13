# PPK Semantic Knowledge Graph

**Specification:** PPK-GRAPH-001  
**Status:** Draft

## Purpose

Connect knowledge records through explicit, typed relationships so people and software can navigate concepts, claims, research, datasets, authors, and discoveries across disciplines.

## Initial relationship vocabulary

- `related_to`
- `cites`
- `supports`
- `contradicts`
- `qualifies`
- `derived_from`
- `replicates`
- `supersedes`
- `part_of`
- `authored_by`

## Edge structure

A relationship should identify its source record, predicate, target record, creator, creation time, and optional evidence or explanation. Relationship assertions are themselves attributable and revisable.

## Implementation strategy

Start with relational tables and indexed foreign keys in PostgreSQL. Build graph queries and projections from canonical records. Introduce a dedicated graph database only after query patterns, scale, and operational requirements justify it.

## Integrity

Validate target existence, prevent invalid self-relations where prohibited, preserve relationship provenance, and distinguish an asserted relationship from a verified fact.
