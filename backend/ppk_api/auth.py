"""Environment-configured bearer credentials and role checks for PPK.

Only SHA-256 token digests are loaded by the API. Plaintext tokens are issued
out-of-band and must be kept in a secret manager or protected environment.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

ROLE_LEVELS = {"reader": 0, "contributor": 1, "curator": 2, "admin": 3}
_TOKEN_DIGEST = re.compile(r"^[a-f0-9]{64}$")
_BEARER = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthPrincipal:
    subject: str
    role: str
    contributor_id: str | None = None
    credential_id: str | None = None

    def event_identity(self) -> dict[str, str]:
        identity = {"subject": self.subject, "role": self.role}
        if self.contributor_id:
            identity["contributor_id"] = self.contributor_id
        if self.credential_id:
            identity["credential_id"] = self.credential_id
        return identity


def load_token_records(raw: str | None = None, records: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    if records is None:
        if not raw:
            return []
        try:
            records = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("PPK_API_TOKENS must be a JSON array") from exc
    if not isinstance(records, list):
        raise ValueError("PPK_API_TOKENS must be a JSON array")
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in records:
        if not isinstance(item, dict):
            raise ValueError("Each PPK API token entry must be an object")
        digest = item.get("token_sha256")
        subject = item.get("subject")
        role = item.get("role")
        contributor_id = item.get("contributor_id")
        if not isinstance(digest, str) or not _TOKEN_DIGEST.fullmatch(digest):
            raise ValueError("Each token_sha256 must be a lowercase SHA-256 hex digest")
        if digest in seen:
            raise ValueError("Duplicate token digest in PPK_API_TOKENS")
        if not isinstance(subject, str) or not subject.strip():
            raise ValueError("Each token entry requires a non-empty subject")
        if not isinstance(role, str) or role not in ROLE_LEVELS:
            raise ValueError("Token role must be reader, contributor, curator, or admin")
        if role == "contributor" and (not isinstance(contributor_id, str) or not contributor_id.startswith("ppk:contributor/")):
            raise ValueError("Contributor credentials require a ppk:contributor/... contributor_id")
        expires_at = item.get("expires_at")
        if expires_at is not None:
            if not isinstance(expires_at, str):
                raise ValueError("expires_at must be an ISO-8601 timestamp")
            try:
                parsed = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError("expires_at must be an ISO-8601 timestamp") from exc
            if parsed.tzinfo is None:
                raise ValueError("expires_at must include a timezone")
        seen.add(digest)
        normalized.append({
            "token_sha256": digest,
            "subject": subject.strip(),
            "role": role,
            "contributor_id": contributor_id,
            "expires_at": expires_at,
        })
    return normalized


def require_role(tokens: list[dict[str, Any]] | Callable[[], list[dict[str, Any]]], minimum_role: str):
    if minimum_role not in ROLE_LEVELS:
        raise ValueError(f"Unknown PPK role: {minimum_role}")

    def dependency(
        credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER),
    ) -> AuthPrincipal:
        available_tokens = tokens() if callable(tokens) else tokens
        if not available_tokens:
            raise HTTPException(
                status_code=503,
                detail={"code": "authentication_not_configured", "message": "Write access is disabled until PPK_API_TOKENS is configured."},
            )
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(
                status_code=401,
                detail={"code": "authentication_required"},
                headers={"WWW-Authenticate": "Bearer"},
            )
        digest = hashlib.sha256(credentials.credentials.encode("utf-8")).hexdigest()
        matched = None
        for entry in available_tokens:
            if hmac.compare_digest(digest, entry["token_sha256"]):
                matched = entry
        if matched is None:
            raise HTTPException(
                status_code=401,
                detail={"code": "invalid_bearer_token"},
                headers={"WWW-Authenticate": "Bearer"},
            )
        expires_at = matched.get("expires_at")
        if expires_at:
            expiry = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            if datetime.now(timezone.utc) >= expiry.astimezone(timezone.utc):
                raise HTTPException(status_code=401, detail={"code": "expired_bearer_token"}, headers={"WWW-Authenticate": "Bearer"})
        if ROLE_LEVELS[matched["role"]] < ROLE_LEVELS[minimum_role]:
            raise HTTPException(
                status_code=403,
                detail={"code": "insufficient_role", "required_role": minimum_role, "actual_role": matched["role"]},
            )
        return AuthPrincipal(
            subject=matched["subject"],
            role=matched["role"],
            contributor_id=matched.get("contributor_id"),
            credential_id=matched.get("credential_id"),
        )

    return dependency
