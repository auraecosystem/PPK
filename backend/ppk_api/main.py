"""PPK Core Alpha REST API.

This first implementation intentionally exposes public records only. It uses
SQLite for a zero-configuration local deployment and keeps immutable revision
snapshots for auditability. It is a foundation, not a production trust system.
"""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Response
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA = ROOT / "schemas" / "knowledge.schema.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def connect(db_path: str) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(db_path: str) -> None:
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
            CREATE INDEX IF NOT EXISTS idx_knowledge_updated
                ON knowledge_records(updated_at DESC);
            """
        )
        connection.commit()


def create_app(
    db_path: str | Path | None = None,
    schema_path: str | Path | None = None,
) -> FastAPI:
    database = str(db_path or os.environ.get("PPK_DATABASE_PATH", "ppk.sqlite3"))
    schema_file = Path(schema_path or os.environ.get("PPK_SCHEMA_PATH", DEFAULT_SCHEMA))
    schema = json.loads(schema_file.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())

    app = FastAPI(
        title="Project Public Knowledge API",
        version="0.1.0",
        description=(
            "PPK Core Alpha API for public, versioned knowledge records. "
            "Verification labels describe review state; they are not guarantees of truth."
        ),
        openapi_tags=[
            {"name": "system", "description": "Service health and capability."},
            {"name": "knowledge", "description": "Public knowledge records and revision history."},
        ],
    )

    @app.on_event("startup")
    def startup() -> None:
        initialize_database(database)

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

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "ppk-api", "version": "0.1.0"}

    @app.post("/v1/knowledge", status_code=201, tags=["knowledge"])
    def create_knowledge(record: dict[str, Any], response: Response) -> dict[str, Any]:
        validate_record(record)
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
                connection.commit()
        except sqlite3.IntegrityError:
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
    ) -> dict[str, Any]:
        if record.get("id") != record_id:
            raise HTTPException(status_code=400, detail={"code": "immutable_identifier"})
        validate_record(record)
        now = utc_now()
        with closing(connect(database)) as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT revision, record_json, created_at FROM knowledge_records WHERE id = ?",
                (record_id,),
            ).fetchone()
            if current is None:
                connection.rollback()
                raise HTTPException(
                    status_code=404,
                    detail={"code": "knowledge_not_found", "id": record_id},
                )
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
                raise HTTPException(
                    status_code=400,
                    detail={"code": "creation_timestamp_is_immutable"},
                )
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
            connection.commit()
        response.headers["ETag"] = f'"{next_revision}"'
        return {
            "record": record,
            "revision": next_revision,
            "created_at": current["created_at"],
            "updated_at": now,
        }

    return app


app = create_app()
