#!/usr/bin/env python3
"""Issue a PPK API bearer token and print its secret-manager record once."""
from __future__ import annotations

import argparse
import hashlib
import json
import secrets
from datetime import datetime


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", required=True, help="Stable service or operator subject")
    parser.add_argument("--role", required=True, choices=("reader", "contributor", "curator", "admin"))
    parser.add_argument("--contributor-id", help="Required for contributor role")
    parser.add_argument("--expires-at", help="Optional timezone-aware ISO-8601 expiry")
    args = parser.parse_args()
    if args.role == "contributor" and not args.contributor_id:
        parser.error("--contributor-id is required for the contributor role")
    if args.contributor_id and not args.contributor_id.startswith("ppk:contributor/"):
        parser.error("--contributor-id must use ppk:contributor/...")
    if args.expires_at:
        try:
            expiry = datetime.fromisoformat(args.expires_at.replace("Z", "+00:00"))
        except ValueError:
            parser.error("--expires-at must be a valid ISO-8601 timestamp")
        if expiry.tzinfo is None:
            parser.error("--expires-at must include a timezone")
    token = secrets.token_urlsafe(32)
    record = {
        "token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
        "subject": args.subject,
        "role": args.role,
    }
    if args.contributor_id:
        record["contributor_id"] = args.contributor_id
    if args.expires_at:
        record["expires_at"] = args.expires_at
    print("Bearer token (store securely; it cannot be recovered):")
    print(token)
    print("\nAdd this digest-only entry to PPK_API_TOKENS:")
    print(json.dumps([record], indent=2))


if __name__ == "__main__":
    main()
