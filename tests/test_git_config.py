"""Check the shared Git settings once installed beside machine-specific ones."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
GIT = shutil.which("git")


@unittest.skipUnless(GIT, "Git is required")
class GitConfigTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="git-config-")
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve() / "home"
        self.home.mkdir()
        # Link a copy, so a write through ~/.config/git can't reach this checkout.
        self.checkout = Path(temporary.name).resolve() / "checkout"
        shutil.copytree(
            ROOT, self.checkout,
            ignore=shutil.ignore_patterns(".git", "__pycache__", "backup"),
        )
        self.environment = {
            key: value for key, value in os.environ.items()
            if not key.startswith("GIT_")
            and key not in {"XDG_CONFIG_HOME", "ZDOTDIR"}
        }
        self.environment.update(HOME=str(self.home), GIT_CONFIG_NOSYSTEM="1")
        self.repository = Path(temporary.name).resolve() / "repository"
        self.repository.mkdir()

    def install(self):
        result = subprocess.run(
            [sys.executable, "-B", str(self.checkout / "sync.py")],
            env=self.environment, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git("init", "-q")[0], 0)
        return result.stdout

    def git(self, *arguments):
        result = subprocess.run(
            [GIT, *arguments], cwd=self.repository, env=self.environment,
            capture_output=True, text=True, timeout=10,
        )
        return result.returncode, result.stdout.strip()

    def test_shared_config_sets_no_identity(self):
        result = subprocess.run(
            [GIT, "config", "--file", str(ROOT / "git/config"), "--get-regexp",
             r"^user\."],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual((result.returncode, result.stdout), (1, ""))

    def test_machine_settings_override_shared_ones(self):
        self.install()
        (self.home / ".gitconfig").write_text(
            "[user]\n\tname = Local Name\n[init]\n\tdefaultBranch = trunk\n"
        )
        self.assertEqual(self.git("config", "user.name"), (0, "Local Name"))
        self.assertEqual(self.git("config", "init.defaultBranch"), (0, "trunk"))
        self.assertEqual(self.git("config", "alias.s"), (0, "status -sb"))

    def test_global_writes_stay_out_of_the_checkout(self):
        self.install()
        shared = (self.checkout / "git/config").read_text()
        self.assertEqual(self.git("config", "--global", "user.email", "me@example.com")[0], 0)
        self.assertEqual((self.checkout / "git/config").read_text(), shared)
        self.assertIn("me@example.com", (self.home / ".gitconfig").read_text())
        self.assertFalse((self.home / ".gitconfig").is_symlink())

    def test_new_repositories_start_on_main(self):
        self.install()
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD"), (0, "main"))

    def test_branches_stay_linear_and_tidy(self):
        self.install()
        expected = {
            "fetch.prune": "true",
            "pull.ff": "only",
            "push.autoSetupRemote": "true",
        }
        for key, value in expected.items():
            self.assertEqual(self.git("config", "--get", key), (0, value), key)

    def test_global_ignore_keeps_project_files_visible(self):
        self.install()
        ignored = [".env.local", "node_modules/", "Thumbs.db", "debug.log"]
        visible = ["migrations/0001_init.sql", ".env.example", "build.zip", ".vscode/settings.json"]
        for path in ignored:
            self.assertEqual(self.git("check-ignore", "-q", "--no-index", path)[0], 0, path)
        for path in visible:
            self.assertEqual(self.git("check-ignore", "-q", "--no-index", path)[0], 1, path)

    def test_install_keeps_an_existing_machine_config(self):
        (self.home / ".gitconfig").write_text("[user]\n\tname = Existing\n")
        self.assertNotIn(".gitconfig", self.install())
        self.assertEqual(self.git("config", "user.name"), (0, "Existing"))

    def test_install_replaces_the_old_gitconfig_link_and_keeps_gitlocal(self):
        (self.home / ".gitlocal").write_text("[user]\n\tname = From Gitlocal\n")
        (self.home / ".gitconfig").symlink_to(self.checkout / "home/.gitconfig")
        output = self.install()
        self.assertIn(f"Replaced old link with: {self.home / '.gitconfig'}", output)
        self.assertFalse((self.home / ".gitconfig").is_symlink())
        self.assertEqual(self.git("config", "user.name"), (0, "From Gitlocal"))


if __name__ == "__main__":
    unittest.main()
