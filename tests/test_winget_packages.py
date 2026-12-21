"""Check the Windows app list against what winget import requires."""

import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WingetPackagesTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "windows/winget.json").read_text())
        self.ids = [
            package["PackageIdentifier"]
            for source in self.data["Sources"]
            for package in source["Packages"]
        ]

    def test_every_source_has_the_details_winget_needs(self):
        for source in self.data["Sources"]:
            details = source["SourceDetails"]
            for key in ("Name", "Identifier", "Argument", "Type"):
                self.assertTrue(details[key], key)
            self.assertTrue(source["Packages"])

    def test_apps_are_listed_once(self):
        self.assertEqual(len(self.ids), len(set(self.ids)))

    def test_wsl_installs_before_ubuntu(self):
        self.assertLess(
            self.ids.index("Microsoft.WSL"), self.ids.index("Canonical.Ubuntu")
        )


if __name__ == "__main__":
    unittest.main()
