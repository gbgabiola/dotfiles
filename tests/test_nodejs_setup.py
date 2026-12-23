"""Check the Node.js setup prompts without downloading nvm or Node.js."""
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

    def run_with_nvm(self, answers, default="N/A", installed=()):
        """Run with a stub nvm whose newest LTS release is v2.0.0."""
        temporary = tempfile.TemporaryDirectory(prefix="nodejs-setup-")
        self.addCleanup(temporary.cleanup)
        nvm_dir = Path(temporary.name)
        log = nvm_dir / "calls"
        (nvm_dir / "nvm.sh").write_text(
            f'installed=({" ".join(installed)})\n'
            'nvm() {\n'
            '  case "$1 $2" in\n'
            '    "version-remote --lts") echo v2.0.0 ;;\n'
            f'    "version default") echo "{default}" ;;\n'
            '    version*) (( ${installed[(Ie)$2]} )) && echo "$2" || echo N/A ;;\n'
            '    *) echo "$*" >> "$NVM_DIR/calls" ;;\n'
            '  esac\n'
            '}\n'
        )
        result = subprocess.run(
            ["zsh", str(ROOT / "scripts/nodejs.zsh")],
            input=answers, text=True, capture_output=True,
            env=dict(os.environ, NVM_DIR=str(nvm_dir)), timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Already installed: nvm", result.stdout)
        return result, log.read_text().splitlines() if log.exists() else []

    def test_node_is_offered_separately_from_nvm(self):
        for answer, calls in (("n\n", []), ("y\n", ["install v2.0.0"])):
            with self.subTest(answer=answer):
                self.assertEqual(self.run_with_nvm(answer)[1], calls)

    def test_current_lts_is_not_offered(self):
        result, calls = self.run_with_nvm("", "v2.0.0", ["v2.0.0"])
        self.assertIn("Up to date: Node.js LTS v2.0.0", result.stdout)
        self.assertEqual(calls, [])

    def test_newer_lts_becomes_the_default_only_when_accepted(self):
        for answers, calls in (
            ("n\n", []),
            ("y\nn\n", ["install v2.0.0"]),
            ("y\ny\n", ["install v2.0.0", "alias default 2.0.0"]),
        ):
            with self.subTest(answers=answers):
                result, made = self.run_with_nvm(answers, "v1.0.0", ["v1.0.0"])
                self.assertIn("next to your default, v1.0.0?", result.stdout)
                self.assertEqual(made, calls)


if __name__ == "__main__":
    unittest.main()
