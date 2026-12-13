import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.ppk_api.main import create_app


class KnowledgeApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(Path(self.temp_dir.name) / "test.sqlite3"))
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
        }

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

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

    def test_missing_record_returns_404(self):
        response = self.client.get("/v1/knowledge/ppk:knowledge/missing")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
