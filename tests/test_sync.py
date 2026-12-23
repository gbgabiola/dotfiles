"""Check sync path boundaries and the default home and Zsh targets."""
from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import restore
import sync

ROOT = Path(__file__).resolve().parents[1]


class SyncPathTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="sync paths ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.source = self.root / "source"
        self.source.mkdir()
        (self.source / "config").write_text("shared configuration")
        self.backup = self.root / "backup"

    def run_sync(self, destination, *options):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "sync.py"), str(self.source),
             str(destination), str(self.backup), *options],
            capture_output=True, text=True, timeout=10,
        )

    def assert_rejected(self, destination, *options):
        before = set(self.source.rglob("*"))
        result = self.run_sync(destination, *options)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(set(self.source.rglob("*")), before)
        self.assertFalse(self.backup.exists())
        self.assertEqual((self.source / "config").read_text(), "shared configuration")

    def test_rejects_identical_source_and_destination(self):
        self.assert_rejected(self.source)

    def test_rejects_nested_destination(self):
        destination = self.source / "nested"
        destination.mkdir()
        self.assert_rejected(destination)

    def test_rejects_nested_destination_during_dry_run(self):
        destination = self.source / "nested"
        destination.mkdir()
        self.assert_rejected(destination, "--dry-run")

    def test_rejects_symlink_to_nested_destination(self):
        destination = self.source / "nested"
        destination.mkdir()
        alias = self.root / "destination-alias"
        alias.symlink_to(destination)
        self.assert_rejected(alias)

    def test_allows_a_sibling_destination(self):
        destination = self.root / "destination"
        destination.mkdir()
        result = self.run_sync(destination)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((destination / "config").resolve(), self.source / "config")

    def test_allows_source_beneath_destination_home(self):
        result = self.run_sync(self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "config").resolve(), self.source / "config")


class DefaultTargetTests(unittest.TestCase):
    """Run the default targets in-process, answering yes to replacements."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="sync targets ")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.checkout = root / "checkout"
        self.home = root / "home"
        for directory in (self.checkout / "home", self.checkout / "zsh",
                          self.checkout / "git", self.home):
            directory.mkdir(parents=True)
        (self.checkout / "home/.vimrc").write_text("shared vim")
        (self.checkout / "zsh/.zshrc").write_text("shared zsh")
        self.zdotdir = self.home / ".config/zsh"
        patches = (
            mock.patch.object(sync, "ROOT", self.checkout),
            mock.patch.dict(os.environ, {"HOME": str(self.home)}),
            mock.patch.object(sys.stdin, "isatty", return_value=True),
            mock.patch("builtins.input", return_value="y"),
        )
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        os.environ.pop("ZDOTDIR", None)

    def run_main(self, module, *arguments):
        output = io.StringIO()
        with mock.patch.object(sys, "argv", [module.__name__, *arguments]):
            with redirect_stdout(output), redirect_stderr(io.StringIO()):
                module.main()
        return output.getvalue()

    def test_zsh_replacements_use_their_own_snapshot_and_restore_there(self):
        self.zdotdir.mkdir(parents=True)
        (self.zdotdir / ".zshrc").write_text("personal zsh")
        (self.home / ".vimrc").write_text("personal vim")
        self.run_main(sync)
        snapshots = sorted(path.name for path in (self.checkout / "backup").iterdir())
        # Random suffixes decide the order, so tell the snapshots apart by prefix.
        zsh_snapshots = [name for name in snapshots if name.startswith("sync-zsh-")]
        self.assertEqual((len(snapshots), len(zsh_snapshots)), (2, 1), snapshots)
        self.assertEqual((self.zdotdir / ".zshrc").resolve(), self.checkout / "zsh/.zshrc")

        for snapshot in snapshots:
            self.run_main(restore, str(self.checkout / "backup" / snapshot))
        self.assertEqual((self.zdotdir / ".zshrc").read_text(), "personal zsh")
        self.assertEqual((self.home / ".vimrc").read_text(), "personal vim")

    def test_explicit_zsh_source_keeps_the_zsh_snapshot_prefix(self):
        self.zdotdir.mkdir(parents=True)
        (self.zdotdir / ".zshrc").write_text("personal zsh")
        self.run_main(sync, str(self.checkout / "zsh"), str(self.zdotdir))
        snapshot, = (self.checkout / "backup").iterdir()
        self.assertTrue(snapshot.name.startswith("sync-zsh-"), snapshot.name)
        self.assertFalse(os.path.lexists(self.home / ".vimrc"))

    def test_rejects_a_file_where_the_zsh_directory_belongs(self):
        (self.home / ".config").write_text("not a directory")
        with self.assertRaises(SystemExit):
            self.run_main(sync)
        self.assertFalse(os.path.lexists(self.home / ".vimrc"))



class SyncHelpTests(unittest.TestCase):
    def test_help_names_every_default_target_and_argument(self):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "sync.py"), "--help"],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        help_text = " ".join(result.stdout.split())
        defaults = help_text.partition("Without a source,")[2]
        for source, _, _ in sync.default_targets():
            self.assertIn(f"{source.name}/", defaults)
        self.assertIn("git/ into ~/.config/git", defaults)
        for argument in ("source", "destination", "backup"):
            self.assertRegex(help_text, rf"\b{argument} \w", argument)


if __name__ == "__main__":
    unittest.main()
