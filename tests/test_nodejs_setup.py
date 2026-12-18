"""Check the Node.js setup prompt without downloading nvm or Node.js."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("zsh"), "Zsh is required")
class NodeSetupTests(unittest.TestCase):
    def run_setup(self, answers):
        temporary = tempfile.TemporaryDirectory(prefix="nodejs-setup-")
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        home = directory / "home"
        home.mkdir()
        binary = directory / "bin"
        binary.mkdir()
        curl = binary / "curl"
        curl.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$CALL_LOG"\nexit 1\n')
        curl.chmod(0o755)
        log = directory / "calls"
        environment = {
            key: value for key, value in os.environ.items() if key != "NVM_DIR"
        }
        environment.update(
            HOME=str(home), CALL_LOG=str(log),
            PATH=str(binary) + os.pathsep + os.environ["PATH"],
        )
        result = subprocess.run(
            ["zsh", str(ROOT / "scripts/nodejs.zsh")],
            input=answers, text=True, capture_output=True, env=environment,
            cwd=directory, timeout=10,
        )
        self.assertFalse(log.exists(), "nvm download was attempted")
        self.assertEqual(list(home.iterdir()), [])
        return result

    def test_declining_installs_nothing(self):
        result = self.run_setup("n\n")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_answer_is_reported(self):
        result = self.run_setup("")
        self.assertEqual(result.returncode, 1)
        self.assertIn("No answer received", result.stderr)


if __name__ == "__main__":
    unittest.main()
