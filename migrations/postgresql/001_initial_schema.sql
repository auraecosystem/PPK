-- PPK PostgreSQL schema, migration 001.
CREATE TABLE IF NOT EXISTS knowledge_records (id TEXT PRIMARY KEY, revision INTEGER NOT NULL CHECK (revision >= 1), record_json TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS knowledge_revisions (id TEXT NOT NULL, revision INTEGER NOT NULL, record_json TEXT NOT NULL, recorded_at TEXT NOT NULL, PRIMARY KEY (id, revision), FOREIGN KEY (id) REFERENCES knowledge_records(id));
CREATE TABLE IF NOT EXISTS evidence_sources (id TEXT PRIMARY KEY, revision INTEGER NOT NULL CHECK (revision >= 1), source_json TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS source_revisions (id TEXT NOT NULL, revision INTEGER NOT NULL, source_json TEXT NOT NULL, recorded_at TEXT NOT NULL, PRIMARY KEY (id, revision), FOREIGN KEY (id) REFERENCES evidence_sources(id));
CREATE TABLE IF NOT EXISTS contributors (id TEXT PRIMARY KEY, revision INTEGER NOT NULL CHECK (revision >= 1), contributor_json TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS contributor_revisions (id TEXT NOT NULL, revision INTEGER NOT NULL, contributor_json TEXT NOT NULL, recorded_at TEXT NOT NULL, PRIMARY KEY (id, revision), FOREIGN KEY (id) REFERENCES contributors(id));
CREATE TABLE IF NOT EXISTS provenance_events (sequence BIGINT PRIMARY KEY, event_json TEXT NOT NULL, previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL UNIQUE);
CREATE INDEX IF NOT EXISTS idx_knowledge_updated ON knowledge_records(updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_sources_updated ON evidence_sources(updated_at DESC);
