"""Check the WSL reference against the shell configuration that relies on it."""

import configparser
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WslConfigTests(unittest.TestCase):
    def setUp(self):
        # strict rejects duplicate sections and keys, which WSL would ignore.
        self.config = configparser.ConfigParser(strict=True)
        self.config.read_string((ROOT / "etc/wsl.conf").read_text())

    def test_systemd_starts_with_the_distribution(self):
        self.assertTrue(self.config.getboolean("boot", "systemd"))

    def test_drives_stay_where_the_shell_functions_expect_them(self):
        root = self.config.get("automount", "root", fallback="/mnt/")
        self.assertEqual(root.rstrip("/") + "/c", "/mnt/c")
        self.assertIn("-E /mnt/c", (ROOT / "zsh/functions.zsh").read_text())


if __name__ == "__main__":
    unittest.main()
