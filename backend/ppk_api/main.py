"""PPK Core Alpha REST API.

The development service uses SQLite for local operation. Public records and
source metadata are versioned; this is not yet a production trust system.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import psycopg
from psycopg.rows import dict_row

from fastapi import Depends, FastAPI, HTTPException, Query, Response

from backend.ppk_api.auth import AuthPrincipal, load_token_records, require_role
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA = ROOT / "schemas" / "knowledge.schema.json"
DEFAULT_CONTRIBUTOR_SCHEMA = ROOT / "schemas" / "contributor.schema.json"
SOURCE_ID = re.compile(r"^ppk:source/[A-Za-z0-9][A-Za-z0-9._~/-]*$")
SOURCE_TYPES = {"publication", "website", "dataset", "book", "archive", "interview", "other"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class PostgresConnection:
    """Small DB-API compatibility layer for the API's parameterized SQL."""
    is_postgres = True
    def __init__(self, url: str):
        self.raw = psycopg.connect(url.replace("postgres://", "postgresql://", 1), row_factory=dict_row)
    def execute(self, statement: str, parameters: tuple[Any, ...] = ()) -> Any:
        if statement.strip().upper() == "BEGIN IMMEDIATE":
            # psycopg starts a transaction automatically on the first statement.
            return self.raw.execute("SELECT 1")
        statement = statement.replace("?", "%s")
        return self.raw.execute(statement, parameters)
    def commit(self) -> None:
        self.raw.commit()
    def close(self) -> None:
        self.raw.close()


def connect(db_path: str) -> Any:
    if db_path.startswith(("postgresql://", "postgres://")):
        return PostgresConnection(db_path)
    connection = sqlite3.connect(db_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def run_postgres_migrations(database_url: str) -> None:
    migration_dir = ROOT / "migrations" / "postgresql"
    migrations = sorted(migration_dir.glob("*.sql"))
    if not migrations:
        raise RuntimeError(f"No PostgreSQL migrations found in {migration_dir}")
    with closing(connect(database_url)) as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
        connection.execute("SELECT pg_advisory_xact_lock(7412052027)")
        applied = {row["version"] for row in connection.execute("SELECT version FROM schema_migrations").fetchall()}
        for migration in migrations:
            if migration.stem in applied:
                continue
            for statement in migration.read_text(encoding="utf-8").split(";"):
                if statement.strip():
                    connection.execute(statement.strip())
            connection.execute("INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)", (migration.stem, utc_now()))
        connection.commit()


def initialize_database(db_path: str) -> None:
    if db_path.startswith(("postgresql://", "postgres://")):
        run_postgres_migrations(db_path)
        return
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(db_path)) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS knowledge_records (
                id TEXT PRIMARY KEY,
                revision INTEGER NOT NULL CHECK (revision >= 1),
                record_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS knowledge_revisions (
                id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                record_json TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                PRIMARY KEY (id, revision),
                FOREIGN KEY (id) REFERENCES knowledge_records(id)
            );
            CREATE TABLE IF NOT EXISTS evidence_sources (
                id TEXT PRIMARY KEY,
                revision INTEGER NOT NULL CHECK (revision >= 1),
                source_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS source_revisions (
                id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                source_json TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                PRIMARY KEY (id, revision),
                FOREIGN KEY (id) REFERENCES evidence_sources(id)
            );
            CREATE TABLE IF NOT EXISTS contributors (
                id TEXT PRIMARY KEY,
                revision INTEGER NOT NULL CHECK (revision >= 1),
                contributor_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS contributor_revisions (
                id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                contributor_json TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                PRIMARY KEY (id, revision),
                FOREIGN KEY (id) REFERENCES contributors(id)
            );
            CREATE TABLE IF NOT EXISTS provenance_events (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                event_json TEXT NOT NULL,
                previous_hash TEXT NOT NULL,
                event_hash TEXT NOT NULL UNIQUE
            );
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
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                credential_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                actor_subject TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                metadata_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_api_credentials_active
                ON api_credentials(revoked_at, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_credential_events_id
                ON credential_events(credential_id, sequence DESC);
            CREATE INDEX IF NOT EXISTS idx_knowledge_updated
                ON knowledge_records(updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_sources_updated
                ON evidence_sources(updated_at DESC);
            """
        )
        connection.commit()


def append_provenance_event(connection: Any, *, subject_id: str, revision: int, event_type: str, record: dict[str, Any], timestamp: str, actor: AuthPrincipal | None = None) -> dict[str, Any]:
    if getattr(connection, "is_postgres", False):
        connection.execute("SELECT pg_advisory_xact_lock(7412052026)")
    previous = connection.execute("SELECT sequence, event_hash FROM provenance_events ORDER BY sequence DESC LIMIT 1").fetchone()
    sequence = previous["sequence"] + 1 if previous else 1
    previous_hash = previous["event_hash"] if previous else "0" * 64
    actor_claims = [{"identifier": a.get("identifier"), "name": a.get("name"), "kind": a.get("kind")} for a in record.get("authors", [])]
    payload = {
        "sequence": sequence, "timestamp": timestamp, "event_type": event_type,
        "subject_id": subject_id, "subject_revision": revision,
        "actor_claims": actor_claims, "actor_attribution": "authenticated_api_credential" if actor else "unverified",
        "actor_identity": actor.event_identity() if actor else None,
        "payload_sha256": hashlib.sha256(json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest(),
        "previous_hash": previous_hash,
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    event_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    connection.execute("INSERT INTO provenance_events (sequence, event_json, previous_hash, event_hash) VALUES (?, ?, ?, ?)", (sequence, canonical, previous_hash, event_hash))
    return {**payload, "event_hash": event_hash}


def verify_provenance_chain(connection: Any) -> dict[str, Any]:
    rows = connection.execute("SELECT sequence, event_json, previous_hash, event_hash FROM provenance_events ORDER BY sequence ASC").fetchall()
    previous_hash = "0" * 64
    for expected, row in enumerate(rows, start=1):
        event = json.loads(row["event_json"])
        canonical = json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        calculated = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if row["sequence"] != expected or row["previous_hash"] != previous_hash or event.get("sequence") != expected or event.get("previous_hash") != previous_hash or calculated != row["event_hash"]:
            return {"valid": False, "checked_events": expected - 1, "failed_sequence": row["sequence"]}
        previous_hash = row["event_hash"]
    return {"valid": True, "checked_events": len(rows), "head_hash": previous_hash}


def create_app(
    db_path: str | Path | None = None,
    schema_path: str | Path | None = None,
    auth_tokens: list[dict[str, Any]] | None = None,
) -> FastAPI:
    database = str(db_path or os.environ.get("PPK_DATABASE_URL") or os.environ.get("PPK_DATABASE_PATH", "ppk.sqlite3"))
    token_records = load_token_records(os.environ.get("PPK_API_TOKENS"), auth_tokens)
    schema_file = Path(schema_path or os.environ.get("PPK_SCHEMA_PATH", DEFAULT_SCHEMA))
    schema = json.loads(schema_file.read_text(encoding="utf-8"))
    contributor_schema = json.loads(DEFAULT_CONTRIBUTOR_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator.check_schema(contributor_schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    contributor_validator = Draft202012Validator(
        contributor_schema, format_checker=FormatChecker()
    )

    app = FastAPI(
        title="Project Public Knowledge API",
        version="0.7.0",
        description=(
            "PPK Core Alpha API for public, versioned knowledge records and evidence sources. "
            "Verification labels describe review state; they are not guarantees of truth."
        ),
        openapi_tags=[
            {"name": "system", "description": "Service health and capability."},
            {"name": "authentication", "description": "Bearer-token identity and role information."},
            {"name": "knowledge", "description": "Public knowledge records and revision history."},
            {"name": "sources", "description": "Evidence-source metadata and revision history."},
            {"name": "contributors", "description": "Public contributor identities and attribution history."},
            {"name": "discovery", "description": "Lexical discovery across public knowledge records."},
        ],
    )

    @app.on_event("startup")
    def startup() -> None:
        initialize_database(database)

    def active_token_records() -> list[dict[str, Any]]:
        records = list(token_records)
        with closing(connect(database)) as connection:
            rows = connection.execute(
                "SELECT credential_id, token_sha256, subject, role, contributor_id, expires_at "
                "FROM api_credentials WHERE revoked_at IS NULL"
            ).fetchall()
        for row in rows:
            records.append({
                "credential_id": row["credential_id"],
                "token_sha256": row["token_sha256"],
                "subject": row["subject"],
                "role": row["role"],
                "contributor_id": row["contributor_id"],
                "expires_at": row["expires_at"],
            })
        return records

    def validate_authenticated_author(record: dict[str, Any], principal: AuthPrincipal) -> None:
        if principal.role != "contributor":
            return
        contributor_id = principal.contributor_id
        with closing(connect(database)) as connection:
            registered = connection.execute(
                "SELECT 1 FROM contributors WHERE id = ?", (contributor_id,)
            ).fetchone()
        if registered is None:
            raise HTTPException(status_code=403, detail={"code": "contributor_identity_not_registered"})
        authors = record.get("authors", [])
        if not any(author.get("identifier") == contributor_id for author in authors):
            raise HTTPException(
                status_code=403,
                detail={"code": "authenticated_contributor_must_be_attributed", "contributor_id": contributor_id},
            )

    def validate_record(record: dict[str, Any]) -> None:
        errors = sorted(validator.iter_errors(record), key=lambda error: list(error.path))
        if errors:
            details = [
                {
                    "path": "/" + "/".join(str(part) for part in error.absolute_path),
                    "message": error.message,
                }
                for error in errors
            ]
            raise HTTPException(
                status_code=422,
                detail={"code": "invalid_knowledge_record", "errors": details},
            )
        if record.get("visibility") != "public":
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "public_api_only",
                    "message": "Core Alpha accepts public records only; authenticated private workspaces are not implemented.",
                },
            )

    def validate_references(record: dict[str, Any]) -> None:
        missing_sources: set[str] = set()
        missing_contributors: set[str] = set()
        with closing(connect(database)) as connection:
            for evidence in record.get("evidence", []):
                for source_id in evidence.get("source_ids", []):
                    found = connection.execute(
                        "SELECT 1 FROM evidence_sources WHERE id = ?", (source_id,)
                    ).fetchone()
                    if found is None:
                        missing_sources.add(source_id)
            for author in record.get("authors", []):
                identifier = author.get("identifier", "")
                if isinstance(identifier, str) and identifier.startswith("ppk:contributor/"):
                    found = connection.execute(
                        "SELECT 1 FROM contributors WHERE id = ?", (identifier,)
                    ).fetchone()
                    if found is None:
                        missing_contributors.add(identifier)
        if missing_sources or missing_contributors:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "unresolved_knowledge_references",
                    "missing_source_ids": sorted(missing_sources),
                    "missing_contributor_ids": sorted(missing_contributors),
                },
            )

    def validate_contributor(contributor: dict[str, Any]) -> None:
        errors = sorted(
            contributor_validator.iter_errors(contributor),
            key=lambda error: list(error.path),
        )
        if errors:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "invalid_contributor",
                    "errors": [
                        {
                            "path": "/" + "/".join(str(part) for part in error.absolute_path),
                            "message": error.message,
                        }
                        for error in errors
                    ],
                },
            )

    def validate_source(source: dict[str, Any]) -> None:
        errors: list[dict[str, str]] = []
        if not isinstance(source.get("id"), str) or not SOURCE_ID.fullmatch(source["id"]):
            errors.append({"path": "/id", "message": "Must be a persistent ppk:source/... identifier."})
        if source.get("type") not in SOURCE_TYPES:
            errors.append({"path": "/type", "message": "Unsupported source type."})
        if not isinstance(source.get("title"), str) or not source["title"].strip():
            errors.append({"path": "/title", "message": "A non-empty title is required."})
        if "url" in source:
            parsed = urlparse(str(source["url"]))
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                errors.append({"path": "/url", "message": "URL must be an absolute HTTP(S) URL."})
        if "doi" in source and (not isinstance(source["doi"], str) or not source["doi"].strip()):
            errors.append({"path": "/doi", "message": "DOI must be a non-empty string."})
        if errors:
            raise HTTPException(
                status_code=422,
                detail={"code": "invalid_evidence_source", "errors": errors},
            )

    @app.post("/v1/auth/credentials", status_code=201, tags=["authentication"])
    def issue_managed_credential(
        payload: dict[str, Any],
        principal: AuthPrincipal = Depends(require_role(active_token_records, "admin")),
    ) -> dict[str, Any]:
        token = secrets.token_urlsafe(32)
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        candidate = {
            "token_sha256": digest,
            "subject": payload.get("subject"),
            "role": payload.get("role"),
            "contributor_id": payload.get("contributor_id"),
            "expires_at": payload.get("expires_at"),
        }
        try:
            validated = load_token_records(records=[candidate])[0]
        except ValueError as exc:
            raise HTTPException(status_code=422, detail={"code": "invalid_credential", "message": str(exc)}) from exc
        expires_at = validated.get("expires_at")
        if expires_at and datetime.fromisoformat(expires_at.replace("Z", "+00:00")) <= datetime.now(timezone.utc):
            raise HTTPException(status_code=422, detail={"code": "credential_expiry_must_be_future"})
        credential_id = str(uuid.uuid4())
        now = utc_now()
        with closing(connect(database)) as connection:
            connection.execute(
                "INSERT INTO api_credentials (credential_id, token_sha256, subject, role, contributor_id, created_at, expires_at, revoked_at, created_by) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?)",
                (credential_id, digest, validated["subject"], validated["role"], validated.get("contributor_id"), now, expires_at, principal.subject),
            )
            connection.execute(
                "INSERT INTO credential_events (credential_id, event_type, actor_subject, occurred_at, metadata_json) VALUES (?, ?, ?, ?, ?)",
                (credential_id, "credential.issued", principal.subject, now, json.dumps({"role": validated["role"], "subject": validated["subject"]}, sort_keys=True)),
            )
            connection.commit()
        return {
            "credential": {"id": credential_id, "subject": validated["subject"], "role": validated["role"], "contributor_id": validated.get("contributor_id"), "created_at": now, "expires_at": expires_at},
            "token": token,
            "token_disclosure": "shown_once",
        }

    @app.get("/v1/auth/credentials", tags=["authentication"])
    def list_managed_credentials(
        principal: AuthPrincipal = Depends(require_role(active_token_records, "admin")),
    ) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            rows = connection.execute(
                "SELECT credential_id, subject, role, contributor_id, created_at, expires_at, revoked_at "
                "FROM api_credentials ORDER BY created_at DESC"
            ).fetchall()
        items = []
        now = datetime.now(timezone.utc)
        for row in rows:
            status = "revoked" if row["revoked_at"] else "active"
            if not row["revoked_at"] and row["expires_at"] and datetime.fromisoformat(row["expires_at"].replace("Z", "+00:00")) <= now:
                status = "expired"
            items.append({"id": row["credential_id"], "subject": row["subject"], "role": row["role"], "contributor_id": row["contributor_id"], "created_at": row["created_at"], "expires_at": row["expires_at"], "revoked_at": row["revoked_at"], "status": status})
        return {"items": items, "count": len(items)}

    @app.post("/v1/auth/credentials/{credential_id}/revoke", tags=["authentication"])
    def revoke_managed_credential(
        credential_id: str,
        principal: AuthPrincipal = Depends(require_role(active_token_records, "admin")),
    ) -> dict[str, Any]:
        if credential_id == principal.credential_id:
            raise HTTPException(status_code=409, detail={"code": "cannot_revoke_current_credential", "message": "Rotate this credential instead to avoid losing the active management session."})
        now = utc_now()
        with closing(connect(database)) as connection:
            row = connection.execute("SELECT credential_id, revoked_at FROM api_credentials WHERE credential_id = ?", (credential_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail={"code": "credential_not_found"})
            if row["revoked_at"]:
                raise HTTPException(status_code=409, detail={"code": "credential_already_revoked"})
            connection.execute("UPDATE api_credentials SET revoked_at = ? WHERE credential_id = ?", (now, credential_id))
            connection.execute(
                "INSERT INTO credential_events (credential_id, event_type, actor_subject, occurred_at, metadata_json) VALUES (?, ?, ?, ?, ?)",
                (credential_id, "credential.revoked", principal.subject, now, "{}"),
            )
            connection.commit()
        return {"id": credential_id, "status": "revoked", "revoked_at": now}

    @app.post("/v1/auth/credentials/{credential_id}/rotate", tags=["authentication"])
    def rotate_managed_credential(
        credential_id: str,
        payload: dict[str, Any] | None = None,
        principal: AuthPrincipal = Depends(require_role(active_token_records, "admin")),
    ) -> dict[str, Any]:
        now = utc_now()
        with closing(connect(database)) as connection:
            old = connection.execute(
                "SELECT credential_id, subject, role, contributor_id, expires_at, revoked_at FROM api_credentials WHERE credential_id = ?",
                (credential_id,),
            ).fetchone()
            if old is None:
                raise HTTPException(status_code=404, detail={"code": "credential_not_found"})
            if old["revoked_at"]:
                raise HTTPException(status_code=409, detail={"code": "credential_already_revoked"})
            expires_at = (payload or {}).get("expires_at", old["expires_at"])
            token = secrets.token_urlsafe(32)
            digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
            candidate = {"token_sha256": digest, "subject": old["subject"], "role": old["role"], "contributor_id": old["contributor_id"], "expires_at": expires_at}
            try:
                validated = load_token_records(records=[candidate])[0]
            except ValueError as exc:
                raise HTTPException(status_code=422, detail={"code": "invalid_credential", "message": str(exc)}) from exc
            expires_at = validated.get("expires_at")
            if expires_at and datetime.fromisoformat(expires_at.replace("Z", "+00:00")) <= datetime.now(timezone.utc):
                raise HTTPException(status_code=422, detail={"code": "credential_expiry_must_be_future"})
            new_id = str(uuid.uuid4())
            rotation_update = connection.execute(
                "UPDATE api_credentials SET revoked_at = ? WHERE credential_id = ? AND revoked_at IS NULL",
                (now, credential_id),
            )
            if rotation_update.rowcount != 1:
                connection.rollback()
                raise HTTPException(status_code=409, detail={"code": "credential_already_revoked"})
            connection.execute(
                "INSERT INTO api_credentials (credential_id, token_sha256, subject, role, contributor_id, created_at, expires_at, revoked_at, created_by) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?)",
                (new_id, digest, old["subject"], old["role"], old["contributor_id"], now, expires_at, principal.subject),
            )
            connection.execute(
                "INSERT INTO credential_events (credential_id, event_type, actor_subject, occurred_at, metadata_json) VALUES (?, ?, ?, ?, ?)",
                (credential_id, "credential.rotated", principal.subject, now, json.dumps({"replacement_id": new_id}, sort_keys=True)),
            )
            connection.execute(
                "INSERT INTO credential_events (credential_id, event_type, actor_subject, occurred_at, metadata_json) VALUES (?, ?, ?, ?, ?)",
                (new_id, "credential.issued_by_rotation", principal.subject, now, json.dumps({"replaces_id": credential_id}, sort_keys=True)),
            )
            connection.commit()
        return {"credential": {"id": new_id, "subject": old["subject"], "role": old["role"], "contributor_id": old["contributor_id"], "created_at": now, "expires_at": expires_at}, "token": token, "token_disclosure": "shown_once", "revoked_credential_id": credential_id}

    @app.get("/v1/auth/credential-events", tags=["authentication"])
    def list_credential_events(
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        principal: AuthPrincipal = Depends(require_role(active_token_records, "admin")),
    ) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            rows = connection.execute(
                "SELECT sequence, credential_id, event_type, actor_subject, occurred_at, metadata_json FROM credential_events ORDER BY sequence DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            total = connection.execute("SELECT COUNT(*) AS count FROM credential_events").fetchone()["count"]
        return {"items": [{"sequence": row["sequence"], "credential_id": row["credential_id"], "event_type": row["event_type"], "actor_subject": row["actor_subject"], "occurred_at": row["occurred_at"], "metadata": json.loads(row["metadata_json"])} for row in rows], "count": total, "limit": limit, "offset": offset}

    @app.get("/v1/auth/me", tags=["authentication"])
    def auth_me(principal: AuthPrincipal = Depends(require_role(active_token_records, "reader"))) -> dict[str, Any]:
        return {"subject": principal.subject, "role": principal.role, "contributor_id": principal.contributor_id}

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "ppk-api", "version": "0.7.0"}

    @app.get("/v1/provenance/events", tags=["provenance"])
    def list_provenance_events(limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0)) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            rows = connection.execute("SELECT sequence, event_json, event_hash FROM provenance_events ORDER BY sequence ASC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
            total = connection.execute("SELECT COUNT(*) AS count FROM provenance_events").fetchone()["count"]
        return {"items": [{**json.loads(r["event_json"]), "event_hash": r["event_hash"]} for r in rows], "count": total, "limit": limit, "offset": offset}

    @app.get("/v1/provenance/verify", tags=["provenance"])
    def provenance_integrity() -> dict[str, Any]:
        with closing(connect(database)) as connection:
            return verify_provenance_chain(connection)

    @app.post("/v1/knowledge", status_code=201, tags=["knowledge"])
    def create_knowledge(record: dict[str, Any], response: Response, principal: AuthPrincipal = Depends(require_role(active_token_records, "contributor"))) -> dict[str, Any]:
        validate_record(record)
        validate_authenticated_author(record, principal)
        validate_references(record)
        now = utc_now()
        payload = json.dumps(record, ensure_ascii=False, sort_keys=True)
        try:
            with closing(connect(database)) as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    "INSERT INTO knowledge_records (id, revision, record_json, created_at, updated_at) VALUES (?, 1, ?, ?, ?)",
                    (record["id"], payload, now, now),
                )
                connection.execute(
                    "INSERT INTO knowledge_revisions (id, revision, record_json, recorded_at) VALUES (?, 1, ?, ?)",
                    (record["id"], payload, now),
                )
                append_provenance_event(connection, subject_id=record["id"], revision=1, event_type="knowledge.created", record=record, timestamp=now, actor=principal)
                connection.commit()
        except (sqlite3.IntegrityError, psycopg.IntegrityError):
            raise HTTPException(
                status_code=409,
                detail={"code": "knowledge_id_exists", "id": record["id"]},
            )
        response.headers["ETag"] = '"1"'
        return {"record": record, "revision": 1, "created_at": now, "updated_at": now}

    @app.get("/v1/knowledge", tags=["knowledge"])
    def list_knowledge(
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        domain: str | None = None,
    ) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            rows = connection.execute(
                "SELECT id, revision, record_json, created_at, updated_at "
                "FROM knowledge_records ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        records = [dict(row) for row in rows]
        if domain:
            records = [
                row for row in records
                if domain in json.loads(row["record_json"]).get("domain", [])
            ]
        return {
            "items": [
                {
                    "record": json.loads(row["record_json"]),
                    "revision": row["revision"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in records
            ],
            "limit": limit,
            "offset": offset,
            "count": len(records),
        }

    @app.get("/v1/search", tags=["discovery"])
    def search_knowledge(
        q: str = Query(min_length=2, max_length=200),
        domain: str | None = None,
        type: str | None = None,
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        terms = [term.casefold() for term in q.split() if term]
        with closing(connect(database)) as connection:
            rows = connection.execute(
                "SELECT id, revision, record_json, created_at, updated_at "
                "FROM knowledge_records ORDER BY updated_at DESC"
            ).fetchall()
        matches = []
        for row in rows:
            record = json.loads(row["record_json"])
            if domain and domain not in record.get("domain", []):
                continue
            if type and type != record.get("type"):
                continue
            searchable = " ".join([
                record.get("title", ""),
                record.get("description", ""),
                " ".join(record.get("domain", [])),
                " ".join(record.get("tags", [])),
            ]).casefold()
            if all(term in searchable for term in terms):
                matches.append({
                    "record": record,
                    "revision": row["revision"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                })
        return {
            "query": q,
            "items": matches[offset:offset + limit],
            "count": len(matches),
            "limit": limit,
            "offset": offset,
            "search_mode": "lexical_substring",
        }

    @app.get("/v1/knowledge/{record_id:path}/revisions", tags=["knowledge"])
    def list_revisions(record_id: str) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            rows = connection.execute(
                "SELECT revision, record_json, recorded_at FROM knowledge_revisions "
                "WHERE id = ? ORDER BY revision ASC",
                (record_id,),
            ).fetchall()
        if not rows:
            raise HTTPException(
                status_code=404,
                detail={"code": "knowledge_not_found", "id": record_id},
            )
        return {
            "id": record_id,
            "items": [
                {
                    "revision": row["revision"],
                    "record": json.loads(row["record_json"]),
                    "recorded_at": row["recorded_at"],
                }
                for row in rows
            ],
        }

    @app.get("/v1/knowledge/{record_id:path}", tags=["knowledge"])
    def get_knowledge(record_id: str, response: Response) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            row = connection.execute(
                "SELECT revision, record_json, created_at, updated_at "
                "FROM knowledge_records WHERE id = ?",
                (record_id,),
            ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "knowledge_not_found", "id": record_id},
            )
        response.headers["ETag"] = f'"{row["revision"]}"'
        return {
            "record": json.loads(row["record_json"]),
            "revision": row["revision"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    @app.put("/v1/knowledge/{record_id:path}", tags=["knowledge"])
    def update_knowledge(
        record_id: str,
        record: dict[str, Any],
        response: Response,
        expected_revision: int = Query(ge=1),
        principal: AuthPrincipal = Depends(require_role(active_token_records, "contributor")),
    ) -> dict[str, Any]:
        if record.get("id") != record_id:
            raise HTTPException(status_code=400, detail={"code": "immutable_identifier"})
        validate_record(record)
        validate_authenticated_author(record, principal)
        validate_references(record)
        now = utc_now()
        with closing(connect(database)) as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT revision, record_json, created_at FROM knowledge_records WHERE id = ?",
                (record_id,),
            ).fetchone()
            if current is None:
                connection.rollback()
                raise HTTPException(status_code=404, detail={"code": "knowledge_not_found", "id": record_id})
            if current["revision"] != expected_revision:
                connection.rollback()
                raise HTTPException(
                    status_code=409,
                    detail={
                        "code": "revision_conflict",
                        "expected_revision": expected_revision,
                        "current_revision": current["revision"],
                    },
                )
            previous = json.loads(current["record_json"])
            if record.get("created_at") != previous.get("created_at"):
                connection.rollback()
                raise HTTPException(status_code=400, detail={"code": "creation_timestamp_is_immutable"})
            next_revision = current["revision"] + 1
            payload = json.dumps(record, ensure_ascii=False, sort_keys=True)
            connection.execute(
                "UPDATE knowledge_records SET revision = ?, record_json = ?, updated_at = ? WHERE id = ?",
                (next_revision, payload, now, record_id),
            )
            connection.execute(
                "INSERT INTO knowledge_revisions (id, revision, record_json, recorded_at) VALUES (?, ?, ?, ?)",
                (record_id, next_revision, payload, now),
            )
            append_provenance_event(connection, subject_id=record_id, revision=next_revision, event_type="knowledge.revised", record=record, timestamp=now, actor=principal)
            connection.commit()
        response.headers["ETag"] = f'"{next_revision}"'
        return {
            "record": record,
            "revision": next_revision,
            "created_at": current["created_at"],
            "updated_at": now,
        }

    @app.post("/v1/contributors", status_code=201, tags=["contributors"])
    def create_contributor(contributor: dict[str, Any], response: Response, principal: AuthPrincipal = Depends(require_role(active_token_records, "curator"))) -> dict[str, Any]:
        validate_contributor(contributor)
        now = utc_now()
        payload = json.dumps(contributor, ensure_ascii=False, sort_keys=True)
        try:
            with closing(connect(database)) as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    "INSERT INTO contributors (id, revision, contributor_json, created_at, updated_at) VALUES (?, 1, ?, ?, ?)",
                    (contributor["id"], payload, now, now),
                )
                connection.execute(
                    "INSERT INTO contributor_revisions (id, revision, contributor_json, recorded_at) VALUES (?, 1, ?, ?)",
                    (contributor["id"], payload, now),
                )
                connection.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail={"code": "contributor_id_exists", "id": contributor["id"]})
        response.headers["ETag"] = '"1"'
        return {"contributor": contributor, "revision": 1, "created_at": now, "updated_at": now}

    @app.get("/v1/contributors", tags=["contributors"])
    def list_contributors(
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            rows = connection.execute(
                "SELECT revision, contributor_json, created_at, updated_at "
                "FROM contributors ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return {
            "items": [
                {
                    "contributor": json.loads(row["contributor_json"]),
                    "revision": row["revision"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ],
            "count": len(rows),
            "limit": limit,
            "offset": offset,
        }

    @app.get("/v1/contributors/{contributor_id:path}/revisions", tags=["contributors"])
    def list_contributor_revisions(contributor_id: str) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            rows = connection.execute(
                "SELECT revision, contributor_json, recorded_at FROM contributor_revisions "
                "WHERE id = ? ORDER BY revision ASC",
                (contributor_id,),
            ).fetchall()
        if not rows:
            raise HTTPException(status_code=404, detail={"code": "contributor_not_found", "id": contributor_id})
        return {
            "id": contributor_id,
            "items": [
                {
                    "revision": row["revision"],
                    "contributor": json.loads(row["contributor_json"]),
                    "recorded_at": row["recorded_at"],
                }
                for row in rows
            ],
        }

    @app.get("/v1/contributors/{contributor_id:path}", tags=["contributors"])
    def get_contributor(contributor_id: str, response: Response) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            row = connection.execute(
                "SELECT revision, contributor_json, created_at, updated_at "
                "FROM contributors WHERE id = ?",
                (contributor_id,),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail={"code": "contributor_not_found", "id": contributor_id})
        response.headers["ETag"] = f'"{row["revision"]}"'
        return {
            "contributor": json.loads(row["contributor_json"]),
            "revision": row["revision"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    @app.put("/v1/contributors/{contributor_id:path}", tags=["contributors"])
    def update_contributor(
        contributor_id: str,
        contributor: dict[str, Any],
        response: Response,
        expected_revision: int = Query(ge=1),
        principal: AuthPrincipal = Depends(require_role(active_token_records, "curator")),
    ) -> dict[str, Any]:
        if contributor.get("id") != contributor_id:
            raise HTTPException(status_code=400, detail={"code": "immutable_identifier"})
        validate_contributor(contributor)
        now = utc_now()
        with closing(connect(database)) as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT revision, created_at FROM contributors WHERE id = ?",
                (contributor_id,),
            ).fetchone()
            if current is None:
                connection.rollback()
                raise HTTPException(status_code=404, detail={"code": "contributor_not_found", "id": contributor_id})
            if current["revision"] != expected_revision:
                connection.rollback()
                raise HTTPException(
                    status_code=409,
                    detail={
                        "code": "revision_conflict",
                        "expected_revision": expected_revision,
                        "current_revision": current["revision"],
                    },
                )
            next_revision = current["revision"] + 1
            payload = json.dumps(contributor, ensure_ascii=False, sort_keys=True)
            connection.execute(
                "UPDATE contributors SET revision = ?, contributor_json = ?, updated_at = ? WHERE id = ?",
                (next_revision, payload, now, contributor_id),
            )
            connection.execute(
                "INSERT INTO contributor_revisions (id, revision, contributor_json, recorded_at) VALUES (?, ?, ?, ?)",
                (contributor_id, next_revision, payload, now),
            )
            connection.commit()
        response.headers["ETag"] = f'"{next_revision}"'
        return {
            "contributor": contributor,
            "revision": next_revision,
            "created_at": current["created_at"],
            "updated_at": now,
        }

    @app.post("/v1/sources", status_code=201, tags=["sources"])
    def create_source(source: dict[str, Any], response: Response, principal: AuthPrincipal = Depends(require_role(active_token_records, "contributor"))) -> dict[str, Any]:
        validate_source(source)
        now = utc_now()
        payload = json.dumps(source, ensure_ascii=False, sort_keys=True)
        try:
            with closing(connect(database)) as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    "INSERT INTO evidence_sources (id, revision, source_json, created_at, updated_at) VALUES (?, 1, ?, ?, ?)",
                    (source["id"], payload, now, now),
                )
                connection.execute(
                    "INSERT INTO source_revisions (id, revision, source_json, recorded_at) VALUES (?, 1, ?, ?)",
                    (source["id"], payload, now),
                )
                connection.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail={"code": "source_id_exists", "id": source["id"]})
        response.headers["ETag"] = '"1"'
        return {"source": source, "revision": 1, "created_at": now, "updated_at": now}

    @app.get("/v1/sources", tags=["sources"])
    def list_sources(
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        type: str | None = None,
    ) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            rows = connection.execute(
                "SELECT revision, source_json, created_at, updated_at "
                "FROM evidence_sources ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        items = [dict(row) for row in rows]
        if type:
            items = [row for row in items if json.loads(row["source_json"]).get("type") == type]
        return {
            "items": [
                {
                    "source": json.loads(row["source_json"]),
                    "revision": row["revision"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in items
            ],
            "count": len(items),
            "limit": limit,
            "offset": offset,
        }

    @app.get("/v1/sources/{source_id:path}/revisions", tags=["sources"])
    def list_source_revisions(source_id: str) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            rows = connection.execute(
                "SELECT revision, source_json, recorded_at FROM source_revisions "
                "WHERE id = ? ORDER BY revision ASC",
                (source_id,),
            ).fetchall()
        if not rows:
            raise HTTPException(status_code=404, detail={"code": "source_not_found", "id": source_id})
        return {
            "id": source_id,
            "items": [
                {
                    "revision": row["revision"],
                    "source": json.loads(row["source_json"]),
                    "recorded_at": row["recorded_at"],
                }
                for row in rows
            ],
        }

    @app.get("/v1/sources/{source_id:path}", tags=["sources"])
    def get_source(source_id: str, response: Response) -> dict[str, Any]:
        with closing(connect(database)) as connection:
            row = connection.execute(
                "SELECT revision, source_json, created_at, updated_at "
                "FROM evidence_sources WHERE id = ?",
                (source_id,),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail={"code": "source_not_found", "id": source_id})
        response.headers["ETag"] = f'"{row["revision"]}"'
        return {
            "source": json.loads(row["source_json"]),
            "revision": row["revision"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    @app.put("/v1/sources/{source_id:path}", tags=["sources"])
    def update_source(
        source_id: str,
        source: dict[str, Any],
        response: Response,
        expected_revision: int = Query(ge=1),
        principal: AuthPrincipal = Depends(require_role(active_token_records, "contributor")),
    ) -> dict[str, Any]:
        if source.get("id") != source_id:
            raise HTTPException(status_code=400, detail={"code": "immutable_identifier"})
        validate_source(source)
        now = utc_now()
        with closing(connect(database)) as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT revision, created_at FROM evidence_sources WHERE id = ?",
                (source_id,),
            ).fetchone()
            if current is None:
                connection.rollback()
                raise HTTPException(status_code=404, detail={"code": "source_not_found", "id": source_id})
            if current["revision"] != expected_revision:
                connection.rollback()
                raise HTTPException(
                    status_code=409,
                    detail={
                        "code": "revision_conflict",
                        "expected_revision": expected_revision,
                        "current_revision": current["revision"],
                    },
                )
            next_revision = current["revision"] + 1
            payload = json.dumps(source, ensure_ascii=False, sort_keys=True)
            connection.execute(
                "UPDATE evidence_sources SET revision = ?, source_json = ?, updated_at = ? WHERE id = ?",
                (next_revision, payload, now, source_id),
            )
            connection.execute(
                "INSERT INTO source_revisions (id, revision, source_json, recorded_at) VALUES (?, ?, ?, ?)",
                (source_id, next_revision, payload, now),
            )
            connection.commit()
        response.headers["ETag"] = f'"{next_revision}"'
        return {
            "source": source,
            "revision": next_revision,
            "created_at": current["created_at"],
            "updated_at": now,
        }

    return app


app = create_app()
