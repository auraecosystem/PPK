import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "contributor.schema.json"


class ContributorSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(
            cls.schema, format_checker=FormatChecker()
        )

    def valid_contributor(self):
        return {
            "schema_version": "1.0.0",
            "id": "ppk:contributor/example-person",
            "display_name": "Example Contributor",
            "kind": "person",
            "identifiers": [
                {"scheme": "orcid", "value": "0000-0002-1825-0097"}
            ],
            "affiliations": ["Example Research Institute"],
            "profile_url": "https://example.org/contributors/example-person",
            "created_at": "2026-12-13T11:00:00Z",
            "attribution_note": "Contributed research and review.",
            "visibility": "public",
        }

    def test_valid_contributor_passes(self):
        self.assertEqual(
            list(self.validator.iter_errors(self.valid_contributor())), []
        )

    def test_missing_display_name_fails(self):
        contributor = self.valid_contributor()
        del contributor["display_name"]
        self.assertTrue(list(self.validator.iter_errors(contributor)))

    def test_invalid_contributor_identifier_fails(self):
        contributor = self.valid_contributor()
        contributor["id"] = "not-a-contributor-id"
        self.assertTrue(list(self.validator.iter_errors(contributor)))

    def test_invalid_kind_fails(self):
        contributor = self.valid_contributor()
        contributor["kind"] = "bot"
        self.assertTrue(list(self.validator.iter_errors(contributor)))

    def test_invalid_profile_url_fails(self):
        contributor = self.valid_contributor()
        contributor["profile_url"] = "not a URL"
        self.assertTrue(list(self.validator.iter_errors(contributor)))

    def test_private_contact_field_is_not_allowed(self):
        contributor = self.valid_contributor()
        contributor["email"] = "person@example.org"
        self.assertTrue(list(self.validator.iter_errors(contributor)))


if __name__ == "__main__":
    unittest.main()
