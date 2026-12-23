"""Integration checks using isolated homes and local Git repositories."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.geteuid() == 0, "Installer requires a regular user")
class InstallUpdateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="dotfiles integration ")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.home = self.directory / "home"
        self.home.mkdir()
        self.environment = {
            key: value for key, value in os.environ.items()
            if key not in {"ZDOTDIR", "XDG_CONFIG_HOME"}
        }
        self.environment["HOME"] = str(self.home)
        self.zdotdir = self.home / ".config/zsh"
        self.checkout = self.directory / "checkout with spaces"
        shutil.copytree(ROOT, self.checkout, ignore=shutil.ignore_patterns(".git", "__pycache__", "backup"))
        subprocess.run(["git", "init", "-q", str(self.checkout)], check=True)

    def run_install(self, *arguments):
        return subprocess.run(
            ["bash", str(self.checkout / "install.sh"), *arguments],
            cwd=self.directory, env=self.environment,
            capture_output=True, text=True, timeout=10,
        )

    def test_dry_run_does_not_write_to_home(self):
        result = self.run_install("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertFalse((self.checkout / "backup").exists())
        self.assertIn(f"Would create directory: {self.zdotdir}", result.stdout)
        self.assertIn(f"Would link: {self.zdotdir / '.zshrc'}", result.stdout)
        self.assertIn(f"Would create: {self.home / '.gitconfig'}", result.stdout)

    def test_install_is_repeatable_and_excludes_local_templates(self):
        for _ in range(2):
            result = self.run_install()
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "", "a repeated install changed links")
        for link, source in (
            (self.home / ".config/git/config", "git/config"),
            (self.home / ".zshenv", "home/.zshenv"),
            (self.zdotdir / ".zshrc", "zsh/.zshrc"),
        ):
            self.assertEqual(link.resolve(), self.checkout / source)
        self.assertFalse(os.path.lexists(self.home / ".zshrc"))
        self.assertTrue((self.home / ".gitconfig").is_file())
        self.assertFalse((self.home / ".gitconfig").is_symlink())
        self.assertFalse((self.home / ".localrc").exists())
        self.assertFalse((self.home / ".localrc.example").exists())
        self.assertFalse((self.checkout / "backup").exists())

    def test_noninteractive_install_preserves_conflicts(self):
        self.zdotdir.mkdir(parents=True)
        (self.home / ".config/git").mkdir()
        targets = (self.home / ".config/git/config", self.zdotdir / ".zshrc")
        for target in targets:
            target.write_text("personal configuration")
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        for target in targets:
            self.assertEqual(target.read_text(), "personal configuration")
            self.assertIn(f"Skipped: {target}", result.stderr)
        self.assertFalse((self.checkout / "backup").exists())

    def test_zsh_files_ignore_a_different_zdotdir(self):
        self.environment["ZDOTDIR"] = str(self.directory / "elsewhere")
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Warning: ZDOTDIR is", result.stderr)
        self.assertEqual((self.zdotdir / ".zshrc").resolve(), self.checkout / "zsh/.zshrc")
        self.assertFalse((self.directory / "elsewhere").exists())

    def test_git_files_warn_about_a_different_config_home(self):
        self.environment["XDG_CONFIG_HOME"] = str(self.directory / "elsewhere")
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Warning: XDG_CONFIG_HOME is", result.stderr)
        self.assertEqual(
            (self.home / ".config/git/config").resolve(), self.checkout / "git/config"
        )

    @unittest.skipUnless(shutil.which("zsh"), "Zsh is required")
    def test_updater_rejects_dirty_checkout_before_fetching(self):
        result = subprocess.run(
            ["zsh", str(self.checkout / "scripts/update.zsh")],
            cwd=self.directory, env=self.environment,
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("local changes", result.stderr)
        self.assertEqual(list(self.home.iterdir()), [])

    def git(self, directory, *arguments):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgsign=false", *arguments],
            cwd=directory, env=self.environment, text=True, stderr=subprocess.PIPE,
        ).strip()

    def prepare_upstream(self):
        self.git(self.checkout, "symbolic-ref", "HEAD", "refs/heads/main")
        self.git(self.checkout, "add", ".")
        self.git(self.checkout, "commit", "-qm", "Initial fixture")
        remote = self.directory / "remote.git"
        self.git(self.directory, "clone", "--bare", str(self.checkout), str(remote))
        self.git(self.checkout, "remote", "add", "origin", str(remote))
        self.git(self.checkout, "fetch", "origin")
        self.git(self.checkout, "branch", "--set-upstream-to=origin/main")
        publisher = self.directory / "publisher"
        self.git(self.directory, "clone", str(remote), str(publisher))
        (publisher / "home/new-config").write_text("upstream")
        self.git(publisher, "add", "home/new-config")
        self.git(publisher, "commit", "-qm", "Add upstream configuration")
        self.git(publisher, "push", "origin", "main")
        return self.git(publisher, "rev-parse", "HEAD")

    @unittest.skipUnless(shutil.which("zsh"), "Zsh is required")
    def test_updater_fast_forwards_and_links_new_configuration(self):
        expected = self.prepare_upstream()
        result = subprocess.run(
            ["zsh", str(self.checkout / "scripts/update.zsh")],
            cwd=self.directory, env=self.environment,
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD"), expected)
        self.assertEqual(
            (self.home / "new-config").resolve(), self.checkout / "home/new-config"
        )
        self.assertEqual((self.home / "new-config").read_text(), "upstream")

    @unittest.skipUnless(shutil.which("zsh"), "Zsh is required")
    def test_updater_rejects_divergent_history_before_installing(self):
        self.prepare_upstream()
        (self.checkout / "local-change").write_text("local")
        self.git(self.checkout, "add", "local-change")
        self.git(self.checkout, "commit", "-qm", "Local change")
        previous = self.git(self.checkout, "rev-parse", "HEAD")
        result = subprocess.run(
            ["zsh", str(self.checkout / "scripts/update.zsh")],
            cwd=self.directory, env=self.environment,
            capture_output=True, text=True, timeout=15,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD"), previous)
        self.assertEqual((self.checkout / "local-change").read_text(), "local")
        self.assertFalse((self.checkout / "home/new-config").exists())
        self.assertEqual(list(self.home.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
