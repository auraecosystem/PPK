import hashlib
import os
import sqlite3

import psycopg
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.ppk_api.main import create_app


class KnowledgeApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "test.sqlite3"
        self.token = "ppk-test-admin-token"
        token_config = [{"token_sha256": hashlib.sha256(self.token.encode()).hexdigest(), "subject": "test:admin", "role": "admin"}]
        self.client = TestClient(create_app(self.database_path, auth_tokens=token_config), headers={"Authorization": f"Bearer {self.token}"})
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.temp_dir.cleanup()

    def record(self):
        return {
            "schema_version": "1.0.0",
            "id": "ppk:knowledge/api-test-001",
            "type": "concept",
            "title": "API test record",
            "description": "A public knowledge record used by API contract tests.",
            "domain": ["software"],
            "authors": [{"name": "PPK Test Suite", "kind": "organization"}],
            "created_at": "2026-12-13T10:00:00Z",
            "version": "1.0.0",
            "sources": [],
            "evidence": [],
            "relationships": [],
            "verification": {"status": "unverified", "reviews": []},
            "provenance": {"origin": "original_submission", "derived_from": []},
            "license": {"identifier": "CC-BY-4.0"},
            "visibility": "public",
            "tags": ["knowledge", "api"],
        }

    def source(self):
        return {
            "id": "ppk:source/example-paper-001",
            "type": "publication",
            "title": "Example research paper",
            "url": "https://example.org/research",
            "doi": "10.0000/example.001",
            "publisher": "Example Institute",
            "published_at": "2026-01-01",
        }

    def test_public_reads_remain_open_but_writes_require_credentials(self):
        anonymous = TestClient(create_app(Path(self.temp_dir.name) / "anonymous.sqlite3", auth_tokens=[]))
        anonymous.__enter__()
        self.assertEqual(anonymous.get("/health").status_code, 200)
        self.assertEqual(anonymous.get("/v1/knowledge").status_code, 200)
        denied = anonymous.post("/v1/knowledge", json=self.record())
        self.assertEqual(denied.status_code, 503)
        self.assertEqual(denied.json()["detail"]["code"], "authentication_not_configured")
        anonymous.__exit__(None, None, None)

    def test_invalid_bearer_token_is_rejected(self):
        anonymous = TestClient(self.client.app, headers={"Authorization": "Bearer not-a-valid-token"})
        response = anonymous.post("/v1/knowledge", json=self.record())
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"]["code"], "invalid_bearer_token")

    def test_reader_can_read_but_cannot_write(self):
        reader_token = "ppk-test-reader-token"
        config = [{"token_sha256": hashlib.sha256(reader_token.encode()).hexdigest(), "subject": "test:reader", "role": "reader"}]
        reader = TestClient(create_app(Path(self.temp_dir.name) / "reader.sqlite3", auth_tokens=config), headers={"Authorization": f"Bearer {reader_token}"})
        reader.__enter__()
        self.assertEqual(reader.get("/v1/knowledge").status_code, 200)
        denied = reader.post("/v1/knowledge", json=self.record())
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()["detail"]["code"], "insufficient_role")
        reader.__exit__(None, None, None)

    def test_contributor_token_must_match_registered_author_identity(self):
        contributor_token = "ppk-test-contributor-token"
        contributor_id = "ppk:contributor/api-test-author"
        config = [{"token_sha256": hashlib.sha256(contributor_token.encode()).hexdigest(), "subject": "test:author", "role": "contributor", "contributor_id": contributor_id}]
        client = TestClient(create_app(self.database_path, auth_tokens=config), headers={"Authorization": f"Bearer {contributor_token}"})
        client.__enter__()
        record = self.record()
        denied = client.post("/v1/knowledge", json=record)
        self.assertEqual(denied.status_code, 403)
        self.client.post("/v1/contributors", json=self.contributor())
        malformed = self.record()
        malformed["authors"] = [None]
        invalid = client.post("/v1/knowledge", json=malformed)
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(invalid.json()["detail"]["code"], "invalid_knowledge_record")
        record["authors"][0]["identifier"] = contributor_id
        accepted = client.post("/v1/knowledge", json=record)
        self.assertEqual(accepted.status_code, 201)
        event = self.client.get("/v1/provenance/events").json()["items"][0]
        self.assertEqual(event["actor_identity"]["contributor_id"], contributor_id)
        client.__exit__(None, None, None)

    def test_expired_token_is_rejected(self):
        expired_token = "ppk-test-expired-token"
        config = [{"token_sha256": hashlib.sha256(expired_token.encode()).hexdigest(), "subject": "test:expired", "role": "admin", "expires_at": "2000-01-01T00:00:00Z"}]
        with TestClient(create_app(self.database_path, auth_tokens=config), headers={"Authorization": f"Bearer {expired_token}"}) as expired:
            response = expired.post("/v1/knowledge", json=self.record())
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json()["detail"]["code"], "expired_bearer_token")

    def test_reader_cannot_manage_contributor_registry(self):
        reader_token = "ppk-test-reader-curator"
        config = [{"token_sha256": hashlib.sha256(reader_token.encode()).hexdigest(), "subject": "test:reader", "role": "reader"}]
        with TestClient(create_app(self.database_path, auth_tokens=config), headers={"Authorization": f"Bearer {reader_token}"}) as reader:
            response = reader.post("/v1/contributors", json=self.contributor())
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["detail"]["code"], "insufficient_role")

    def test_auth_me_returns_credential_principal(self):
        response = self.client.get("/v1/auth/me")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["role"], "admin")
        self.assertEqual(response.json()["subject"], "test:admin")

    def test_managed_credential_issue_list_use_and_revoke(self):
        issued = self.client.post("/v1/auth/credentials", json={"subject": "service:managed", "role": "reader"})
        self.assertEqual(issued.status_code, 201)
        payload = issued.json()
        credential_id = payload["credential"]["id"]
        token = payload["token"]
        self.assertEqual(payload["token_disclosure"], "shown_once")
        listing = self.client.get("/v1/auth/credentials").json()
        item = next(x for x in listing["items"] if x["id"] == credential_id)
        self.assertEqual(item["status"], "active")
        self.assertNotIn("token_sha256", item)
        managed = TestClient(self.client.app, headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(managed.get("/v1/auth/me").status_code, 200)
        revoked = self.client.post(f"/v1/auth/credentials/{credential_id}/revoke")
        self.assertEqual(revoked.status_code, 200)
        denied = managed.get("/v1/auth/me")
        self.assertEqual(denied.status_code, 401)
        events = self.client.get("/v1/auth/credential-events").json()["items"]
        self.assertIn("credential.revoked", [event["event_type"] for event in events])

    def test_managed_credential_rotation_revokes_old_token(self):
        issued = self.client.post("/v1/auth/credentials", json={"subject": "service:rotate", "role": "reader"})
        credential_id = issued.json()["credential"]["id"]
        old_token = issued.json()["token"]
        rotated = self.client.post(f"/v1/auth/credentials/{credential_id}/rotate", json={})
        self.assertEqual(rotated.status_code, 200)
        new_token = rotated.json()["token"]
        old_client = TestClient(self.client.app, headers={"Authorization": f"Bearer {old_token}"})
        new_client = TestClient(self.client.app, headers={"Authorization": f"Bearer {new_token}"})
        self.assertEqual(old_client.get("/v1/auth/me").status_code, 401)
        self.assertEqual(new_client.get("/v1/auth/me").status_code, 200)

    def test_managed_contributor_and_curator_credentials_can_use_write_routes(self):
        contributor = self.contributor()
        self.assertEqual(self.client.post("/v1/contributors", json=contributor).status_code, 201)

        contributor_issued = self.client.post(
            "/v1/auth/credentials",
            json={
                "subject": "managed:contributor",
                "role": "contributor",
                "contributor_id": contributor["id"],
            },
        )
        self.assertEqual(contributor_issued.status_code, 201)
        contributor_client = TestClient(
            self.client.app,
            headers={"Authorization": f"Bearer {contributor_issued.json()['token']}"},
        )
        source = self.source()
        created_source = contributor_client.post("/v1/sources", json=source)
        self.assertEqual(created_source.status_code, 201)
        changed_source = dict(source)
        changed_source["title"] = "Updated by managed contributor"
        updated_source = contributor_client.put(
            f"/v1/sources/{source['id']}?expected_revision=1",
            json=changed_source,
        )
        self.assertEqual(updated_source.status_code, 200)

        curator_issued = self.client.post(
            "/v1/auth/credentials",
            json={"subject": "managed:curator", "role": "curator"},
        )
        self.assertEqual(curator_issued.status_code, 201)
        curator_client = TestClient(
            self.client.app,
            headers={"Authorization": f"Bearer {curator_issued.json()['token']}"},
        )
        changed_contributor = dict(contributor)
        changed_contributor["display_name"] = "Updated by managed curator"
        updated_contributor = curator_client.put(
            f"/v1/contributors/{contributor['id']}?expected_revision=1",
            json=changed_contributor,
        )
        self.assertEqual(updated_contributor.status_code, 200)

    def test_concurrent_rotation_has_single_winner(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        issued = self.client.post(
            "/v1/auth/credentials",
            json={"subject": "service:concurrent-rotate", "role": "reader"},
        )
        self.assertEqual(issued.status_code, 201)
        credential_id = issued.json()["credential"]["id"]
        barrier = Barrier(2)

        def rotate():
            client = TestClient(
                self.client.app,
                headers={"Authorization": f"Bearer {self.token}"},
            )
            barrier.wait()
            return client.post(f"/v1/auth/credentials/{credential_id}/rotate", json={}).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = sorted(executor.map(lambda _: rotate(), range(2)))
        self.assertEqual(statuses, [200, 409])

    def test_invalid_managed_credential_configuration_returns_422(self):
        response = self.client.post(
            "/v1/auth/credentials",
            json={"subject": "service:bad-expiry", "role": "reader", "expires_at": "2030-01-01T00:00:00"},
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"]["code"], "invalid_credential")

    def test_non_admin_cannot_manage_credentials(self):
        reader_token = "ppk-test-credential-reader"
        config = [{"token_sha256": hashlib.sha256(reader_token.encode()).hexdigest(), "subject": "test:reader", "role": "reader"}]
        with TestClient(create_app(self.database_path, auth_tokens=config), headers={"Authorization": f"Bearer {reader_token}"}) as reader:
            response = reader.post("/v1/auth/credentials", json={"subject": "service:x", "role": "reader"})
            self.assertEqual(response.status_code, 403)

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.json()["version"], "0.7.0")

    def test_create_get_and_list_record(self):
        record = self.record()
        created = self.client.post("/v1/knowledge", json=record)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["revision"], 1)
        self.assertEqual(created.headers["etag"], '"1"')

        fetched = self.client.get("/v1/knowledge/ppk:knowledge/api-test-001")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["record"]["title"], record["title"])

        listed = self.client.get("/v1/knowledge?domain=software")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["count"], 1)

    def test_duplicate_identifier_conflicts(self):
        record = self.record()
        self.client.post("/v1/knowledge", json=record)
        response = self.client.post("/v1/knowledge", json=record)
        self.assertEqual(response.status_code, 409)

    def test_invalid_record_is_rejected(self):
        record = self.record()
        record["verification"]["status"] = "guaranteed_true"
        response = self.client.post("/v1/knowledge", json=record)
        self.assertEqual(response.status_code, 422)

    def test_non_public_record_is_rejected(self):
        record = self.record()
        record["visibility"] = "private"
        response = self.client.post("/v1/knowledge", json=record)
        self.assertEqual(response.status_code, 403)

    def test_update_is_versioned_and_stale_write_conflicts(self):
        record = self.record()
        self.client.post("/v1/knowledge", json=record)
        updated = dict(record)
        updated["title"] = "Revised API test record"
        updated["version"] = "1.1.0"

        response = self.client.put(
            "/v1/knowledge/ppk:knowledge/api-test-001?expected_revision=1",
            json=updated,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["revision"], 2)

        stale = self.client.put(
            "/v1/knowledge/ppk:knowledge/api-test-001?expected_revision=1",
            json=updated,
        )
        self.assertEqual(stale.status_code, 409)

        history = self.client.get("/v1/knowledge/ppk:knowledge/api-test-001/revisions")
        self.assertEqual(history.status_code, 200)
        self.assertEqual([item["revision"] for item in history.json()["items"]], [1, 2])

    def test_provenance_ledger_records_create_and_update(self):
        self.client.post("/v1/knowledge", json=self.record())
        changed = dict(self.record())
        changed["title"] = "Changed"
        changed["version"] = "1.1.0"
        self.client.put("/v1/knowledge/ppk:knowledge/api-test-001?expected_revision=1", json=changed)
        events = self.client.get("/v1/provenance/events").json()["items"]
        self.assertEqual([e["event_type"] for e in events], ["knowledge.created", "knowledge.revised"])
        self.assertEqual(events[0]["actor_attribution"], "authenticated_api_credential")
        self.assertEqual(events[0]["actor_identity"]["subject"], "test:admin")
        self.assertEqual(events[1]["previous_hash"], events[0]["event_hash"])
        self.assertEqual(events[1]["actor_identity"]["subject"], "test:admin")
        verified = self.client.get("/v1/provenance/verify").json()
        self.assertTrue(verified["valid"])
        self.assertEqual(verified["checked_events"], 2)

    def test_provenance_verifier_detects_tampering(self):
        self.client.post("/v1/knowledge", json=self.record())
        with sqlite3.connect(Path(self.temp_dir.name) / "test.sqlite3") as db:
            db.execute("UPDATE provenance_events SET event_json = ? WHERE sequence = 1", ('{"tampered":true}',))
            db.commit()
        verified = self.client.get("/v1/provenance/verify").json()
        self.assertFalse(verified["valid"])
        self.assertEqual(verified["failed_sequence"], 1)

    def test_missing_record_returns_404(self):
        response = self.client.get("/v1/knowledge/ppk:knowledge/missing")
        self.assertEqual(response.status_code, 404)

    def test_lexical_search_supports_filters_and_pagination(self):
        self.client.post("/v1/knowledge", json=self.record())
        response = self.client.get("/v1/search?q=public%20knowledge&domain=software&type=concept")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["search_mode"], "lexical_substring")
        self.assertEqual(payload["items"][0]["record"]["id"], self.record()["id"])

        no_match = self.client.get("/v1/search?q=public%20knowledge&type=dataset")
        self.assertEqual(no_match.json()["count"], 0)

    def test_create_and_retrieve_evidence_source(self):
        source = self.source()
        created = self.client.post("/v1/sources", json=source)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["revision"], 1)

        fetched = self.client.get("/v1/sources/ppk:source/example-paper-001")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["source"]["doi"], source["doi"])

        listed = self.client.get("/v1/sources?type=publication")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["count"], 1)

    def test_invalid_source_url_is_rejected(self):
        source = self.source()
        source["url"] = "javascript:alert(1)"
        response = self.client.post("/v1/sources", json=source)
        self.assertEqual(response.status_code, 422)

    def test_source_updates_preserve_revision_history(self):
        source = self.source()
        self.client.post("/v1/sources", json=source)
        updated = dict(source)
        updated["title"] = "Corrected research paper title"

        response = self.client.put(
            "/v1/sources/ppk:source/example-paper-001?expected_revision=1",
            json=updated,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["revision"], 2)

        stale = self.client.put(
            "/v1/sources/ppk:source/example-paper-001?expected_revision=1",
            json=updated,
        )
        self.assertEqual(stale.status_code, 409)

        history = self.client.get("/v1/sources/ppk:source/example-paper-001/revisions")
        self.assertEqual(history.status_code, 200)
        self.assertEqual([item["revision"] for item in history.json()["items"]], [1, 2])


    def contributor(self):
        return {
            "schema_version": "1.0.0",
            "id": "ppk:contributor/api-test-author",
            "display_name": "API Test Author",
            "kind": "person",
            "identifiers": [],
            "affiliations": [],
            "visibility": "public",
        }

    def test_contributor_registry_and_revision_history(self):
        contributor = self.contributor()
        created = self.client.post("/v1/contributors", json=contributor)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["revision"], 1)
        fetched = self.client.get("/v1/contributors/ppk:contributor/api-test-author")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["contributor"]["display_name"], "API Test Author")

        updated = dict(contributor)
        updated["display_name"] = "Updated API Test Author"
        response = self.client.put(
            "/v1/contributors/ppk:contributor/api-test-author?expected_revision=1",
            json=updated,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["revision"], 2)
        stale = self.client.put(
            "/v1/contributors/ppk:contributor/api-test-author?expected_revision=1",
            json=updated,
        )
        self.assertEqual(stale.status_code, 409)
        history = self.client.get(
            "/v1/contributors/ppk:contributor/api-test-author/revisions"
        )
        self.assertEqual([x["revision"] for x in history.json()["items"]], [1, 2])

    def test_knowledge_rejects_unregistered_evidence_source(self):
        record = self.record()
        record["evidence"] = [{
            "id": "evidence-1",
            "relation": "supports",
            "description": "References a source that has not been registered.",
            "source_ids": ["ppk:source/not-registered"],
        }]
        response = self.client.post("/v1/knowledge", json=record)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            response.json()["detail"]["code"], "unresolved_knowledge_references"
        )
        self.assertEqual(
            response.json()["detail"]["missing_source_ids"],
            ["ppk:source/not-registered"],
        )

    def test_knowledge_rejects_unregistered_contributor_identity(self):
        record = self.record()
        record["authors"][0]["identifier"] = "ppk:contributor/not-registered"
        response = self.client.post("/v1/knowledge", json=record)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            response.json()["detail"]["missing_contributor_ids"],
            ["ppk:contributor/not-registered"],
        )

    def test_knowledge_accepts_registered_source_and_contributor_links(self):
        source_response = self.client.post("/v1/sources", json=self.source())
        self.assertEqual(source_response.status_code, 201)
        contributor_response = self.client.post(
            "/v1/contributors", json=self.contributor()
        )
        self.assertEqual(contributor_response.status_code, 201)

        record = self.record()
        record["authors"][0]["identifier"] = "ppk:contributor/api-test-author"
        record["evidence"] = [{
            "id": "evidence-1",
            "relation": "supports",
            "description": "Registered source supports this record.",
            "source_ids": ["ppk:source/example-paper-001"],
        }]
        response = self.client.post("/v1/knowledge", json=record)
        self.assertEqual(response.status_code, 201)

    def test_contributor_duplicate_identifier_conflicts(self):
        contributor = self.contributor()
        self.client.post("/v1/contributors", json=contributor)
        response = self.client.post("/v1/contributors", json=contributor)
        self.assertEqual(response.status_code, 409)



class PostgresPersistenceTests(unittest.TestCase):
    """Integration coverage enabled when PPK_TEST_DATABASE_URL is configured."""
    @classmethod
    def setUpClass(cls):
        cls.database_url = os.environ.get("PPK_TEST_DATABASE_URL")
        if not cls.database_url:
            raise unittest.SkipTest("PPK_TEST_DATABASE_URL is not configured")
    def setUp(self):
        self.token = "ppk-test-admin-token"
        token_config = [{"token_sha256": hashlib.sha256(self.token.encode()).hexdigest(), "subject": "test:admin", "role": "admin"}]
        self.client = TestClient(create_app(self.database_url, auth_tokens=token_config), headers={"Authorization": f"Bearer {self.token}"})
        self.client.__enter__()
        with psycopg.connect(self.database_url) as connection:
            connection.execute("TRUNCATE TABLE credential_events, api_credentials, provenance_events, knowledge_revisions, knowledge_records, source_revisions, evidence_sources, contributor_revisions, contributors RESTART IDENTITY CASCADE")
    def tearDown(self):
        self.client.__exit__(None, None, None)
    def test_postgres_migrations_and_knowledge_lifecycle(self):
        self.assertEqual(self.client.get("/health").json()["version"], "0.7.0")
        record = KnowledgeApiTests.record(self)
        self.assertEqual(self.client.post("/v1/knowledge", json=record).status_code, 201)
        changed = dict(record)
        changed["title"] = "PostgreSQL revision"
        changed["version"] = "1.1.0"
        updated = self.client.put("/v1/knowledge/ppk:knowledge/api-test-001?expected_revision=1", json=changed)
        self.assertEqual(updated.status_code, 200)
        self.assertTrue(self.client.get("/v1/provenance/verify").json()["valid"])
        events = self.client.get("/v1/provenance/events").json()["items"]
        self.assertEqual([e["event_type"] for e in events], ["knowledge.created", "knowledge.revised"])
        from backend.ppk_api.main import initialize_database
        initialize_database(self.database_url)
        with psycopg.connect(self.database_url) as connection:
            versions = connection.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
        self.assertEqual(versions, 2)

    def test_postgres_managed_credential_issue_and_rotation(self):
        issued = self.client.post(
            "/v1/auth/credentials",
            json={"subject": "postgres:rotation-test", "role": "reader"},
        )
        self.assertEqual(issued.status_code, 201)
        credential_id = issued.json()["credential"]["id"]
        old_token = issued.json()["token"]
        rotated = self.client.post(
            f"/v1/auth/credentials/{credential_id}/rotate", json={}
        )
        self.assertEqual(rotated.status_code, 200)
        old_client = TestClient(
            self.client.app, headers={"Authorization": f"Bearer {old_token}"}
        )
        new_client = TestClient(
            self.client.app,
            headers={"Authorization": f"Bearer {rotated.json()['token']}"},
        )
        self.assertEqual(old_client.get("/v1/auth/me").status_code, 401)
        self.assertEqual(new_client.get("/v1/auth/me").status_code, 200)
        events = self.client.get("/v1/auth/credential-events").json()["items"]
        self.assertIn("credential.issued", [event["event_type"] for event in events])
        self.assertIn("credential.rotated", [event["event_type"] for event in events])


if __name__ == "__main__":
    unittest.main()
