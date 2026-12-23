"""Verify extension setup without installing actual extensions."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("zsh"), "Zsh is required")
class VSCodeSetupTests(unittest.TestCase):
    def run_setup(self, answers, fail=False, installed=""):
        temporary = tempfile.TemporaryDirectory(prefix="vscode-setup-")
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        binary = directory / "bin"
        binary.mkdir()
        code = binary / "code"
        code.write_text(
            '#!/bin/sh\n'
            'if [ "$1" = --list-extensions ]; then\n'
            '  printf "%s\\n" $INSTALLED; exit 0\n'
            'fi\n'
            'printf "%s\\n" "$*" >> "$CALL_LOG"\n'
            'if [ "$FAIL_CODE" = 1 ]; then exit 7; fi\n'
        )
        code.chmod(0o755)
        sleep = binary / "sleep"
        sleep.write_text('#!/bin/sh\nprintf "sleep\\n" >> "$CALL_LOG"\n')
        sleep.chmod(0o755)
        log = directory / "calls"
        environment = dict(
            os.environ, PATH=str(binary) + os.pathsep + os.environ["PATH"],
            CALL_LOG=str(log), FAIL_CODE="1" if fail else "0",
            INSTALLED=installed,
        )
        result = subprocess.run(
            ["zsh", str(ROOT / "scripts/vscode.zsh")],
            input=answers, text=True, capture_output=True, env=environment,
            cwd=directory, timeout=10,
        )
        return result, log.read_text().splitlines() if log.exists() else []

    def test_declining_setup_installs_nothing(self):
        result, calls = self.run_setup("n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [])

    def test_only_accepted_extensions_are_installed(self):
        result, calls = self.run_setup("y\ny\n" + "n\n" * 9)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, ["--install-extension dbaeumer.vscode-eslint"])

    def test_uppercase_y_accepts(self):
        result, calls = self.run_setup("Y\nY\n" + "n\n" * 9)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, ["--install-extension dbaeumer.vscode-eslint"])

    def test_installed_extensions_are_skipped_without_asking(self):
        # The listed case differs from the script's, as Marketplace IDs may.
        result, calls = self.run_setup(
            "y\ny\n" + "n\n" * 9, installed="Dbaeumer.vscode-eslint",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dbaeumer.vscode-eslint is already installed", result.stdout)
        self.assertEqual(calls, ["--install-extension esbenp.prettier-vscode"])

    def test_installed_extensions_are_updated_only_when_accepted(self):
        for answer, updates in (("n\n", []), ("y\n", ["--update-extensions"])):
            with self.subTest(answer=answer):
                result, calls = self.run_setup(
                    "y\n" + "n\n" * 9 + answer, installed="dbaeumer.vscode-eslint",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(calls, updates)

    def test_failure_names_the_extension_and_stops(self):
        result, calls = self.run_setup("y\ny\n" + "y\n" * 9, fail=True)
        self.assertEqual(result.returncode, 7)
        self.assertIn("dbaeumer.vscode-eslint", result.stderr)
        self.assertIn("7", result.stderr)
        self.assertEqual(calls, ["--install-extension dbaeumer.vscode-eslint"])


if __name__ == "__main__":
    unittest.main()
