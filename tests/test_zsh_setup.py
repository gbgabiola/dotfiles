"""Check the oh-my-zsh setup helper with a stub git command."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("zsh"), "Zsh is required")
class ZshSetupTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="zsh setup ")
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        self.home = directory / "home"
        self.home.mkdir()
        binary = directory / "bin"
        binary.mkdir()
        git = binary / "git"
        # Record each clone and create its target, the last argument.
        git.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$*" >> "$CALL_LOG"\n'
            'for target; do :; done\nmkdir -p "$target"\n'
        )
        git.chmod(0o755)
        self.log = directory / "calls"
        self.environment = {
            key: value for key, value in os.environ.items()
            if key not in {"ZDOTDIR", "ZSH", "ZSH_CUSTOM"}
        }
        self.environment.update(
            HOME=str(self.home), CALL_LOG=str(self.log),
            PATH=str(binary) + os.pathsep + os.environ["PATH"],
        )
        self.oh_my_zsh = self.home / ".config/zsh/oh-my-zsh"

    def run_setup(self, answers):
        return subprocess.run(
            ["zsh", str(ROOT / "scripts/zsh.zsh")], input=answers, text=True,
            capture_output=True, env=self.environment, cwd=self.home, timeout=10,
        )

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_declining_or_no_answer_installs_nothing(self):
        for answers, status in (("n\n", 0), ("", 1)):
            with self.subTest(answers=answers):
                result = self.run_setup(answers)
                self.assertEqual(result.returncode, status, result.stderr)
                self.assertEqual(self.calls(), [])
                self.assertEqual(list(self.home.iterdir()), [])

    def test_installs_pinned_releases_into_zdotdir(self):
        result = self.run_setup("y\n" * 4)
        self.assertEqual(result.returncode, 0, result.stderr)
        custom = self.oh_my_zsh / "custom"
        self.assertEqual(self.calls(), [
            f"clone --quiet -- https://github.com/ohmyzsh/ohmyzsh.git {self.oh_my_zsh}",
            "-c advice.detachedHead=false clone --quiet --depth 1 --branch v1.21.0 -- "
            f"https://github.com/romkatv/powerlevel10k.git {custom}/themes/powerlevel10k",
            "-c advice.detachedHead=false clone --quiet --depth 1 --branch v0.7.1 -- "
            "https://github.com/zsh-users/zsh-autosuggestions.git "
            f"{custom}/plugins/zsh-autosuggestions",
            "-c advice.detachedHead=false clone --quiet --depth 1 --branch 0.8.0 -- "
            "https://github.com/zsh-users/zsh-syntax-highlighting.git "
            f"{custom}/plugins/zsh-syntax-highlighting",
        ])

    def test_each_plugin_can_be_skipped(self):
        result = self.run_setup("y\nn\ny\n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.calls()), 2)
        self.assertIn("zsh-autosuggestions", self.calls()[1])

    def test_does_not_reinstall_existing_checkouts(self):
        (self.oh_my_zsh / "custom/plugins/zsh-autosuggestions").mkdir(parents=True)
        result = self.run_setup("y\n" * 2)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.calls()), 2)
        self.assertIn("Already installed: oh-my-zsh", result.stdout)
        self.assertNotIn("zsh-autosuggestions", "".join(self.calls()))


if __name__ == "__main__":
    unittest.main()
