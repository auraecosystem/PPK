import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "knowledge.schema.json"


class KnowledgeSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(
            cls.schema, format_checker=FormatChecker()
        )

    def valid_record(self):
        return {
            "schema_version": "1.0.0",
            "id": "ppk:knowledge/example-001",
            "type": "concept",
            "title": "Example concept",
            "description": "A minimal example record used by the schema tests.",
            "domain": ["science"],
            "authors": [{"name": "Example Contributor", "kind": "person"}],
            "created_at": "2026-12-13T10:00:00Z",
            "version": "1.0.0",
            "sources": [],
            "evidence": [],
            "relationships": [],
            "verification": {"status": "unverified", "reviews": []},
            "provenance": {"origin": "original_submission", "derived_from": []},
            "license": {"identifier": "CC-BY-4.0"},
            "visibility": "public"
        }

    def test_valid_record_passes(self):
        self.assertEqual(list(self.validator.iter_errors(self.valid_record())), [])

    def test_missing_required_field_fails(self):
        record = self.valid_record()
        del record["id"]
        self.assertTrue(list(self.validator.iter_errors(record)))

    def test_invalid_identifier_fails(self):
        record = self.valid_record()
        record["id"] = "not-a-ppk-id"
        self.assertTrue(list(self.validator.iter_errors(record)))

    def test_unknown_verification_state_fails(self):
        record = self.valid_record()
        record["verification"]["status"] = "guaranteed_true"
        self.assertTrue(list(self.validator.iter_errors(record)))

    def test_unknown_top_level_field_fails(self):
        record = self.valid_record()
        record["unreviewed_override"] = True
        self.assertTrue(list(self.validator.iter_errors(record)))


if __name__ == "__main__":
    unittest.main()
