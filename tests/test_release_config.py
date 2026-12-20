"""Check that the release files agree on the current version."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseConfigTests(unittest.TestCase):
    def test_version_file_matches_the_manifest(self):
        manifest = json.loads((ROOT / ".release-please-manifest.json").read_text())
        version = (ROOT / "version.txt").read_text().strip()
        self.assertRegex(manifest["."], r"^\d+\.\d+\.\d+$")
        self.assertEqual(version, manifest["."])


if __name__ == "__main__":
    unittest.main()
