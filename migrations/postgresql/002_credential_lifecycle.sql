-- PPK PostgreSQL schema, migration 002: persistent API credential lifecycle.
CREATE TABLE IF NOT EXISTS api_credentials (
    credential_id TEXT PRIMARY KEY,
    token_sha256 TEXT NOT NULL UNIQUE,
    subject TEXT NOT NULL,
    role TEXT NOT NULL,
    contributor_id TEXT,
    created_at TEXT NOT NULL,
    expires_at TEXT,
    revoked_at TEXT,
    created_by TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS credential_events (
    sequence BIGSERIAL PRIMARY KEY,
    credential_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    actor_subject TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_api_credentials_active ON api_credentials(revoked_at, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_credential_events_id ON credential_events(credential_id, sequence DESC);
