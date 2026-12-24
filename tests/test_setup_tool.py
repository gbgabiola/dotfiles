"""Run tool.zsh against local Git repositories and stand-in commands."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ZSH = shutil.which("zsh")

FAKE_NVM = """\
nvm() {
  print -r -- "nvm $*" >> "$CALL_LOG"
  local versions="$NVM_DIR/versions/node" default="$NVM_DIR/alias/default"
  case $1 in
    deactivate) ;;
    install) mkdir -p "$versions/v$2" ;;
    uninstall)
      rmdir "$versions/v$2" || return
      [[ "$(cat "$default")" == "$2" ]] && rm "$default" ;;
    alias) print -r -- "$3" > "$default" ;;
    version)
      case $2 in
        default) [[ -f $default ]] && print "v$(<"$default")" || { print N/A; return 3 } ;;
        node) ls "$versions" | sort -V | tail -1 ;;
        *) print "v$2" ;;
      esac ;;
    exec) [[ $* != *broken* ]] ;;
  esac
}
"""


@unittest.skipUnless(ZSH, "Zsh is required")
class ToolTestCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="setup tool ")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.home = self.directory / "home"
        self.home.mkdir()
        self.binary = self.directory / "bin"
        self.binary.mkdir()
        self.remotes = self.directory / "remotes"
        self.log = self.directory / "calls"
        self.environment = {
            "HOME": str(self.home), "PATH": f"{self.binary}:/usr/bin:/bin",
            "CALL_LOG": str(self.log), "GIT_CONFIG_NOSYSTEM": "1",
        }
        # Fetch every GitHub repository from a local folder instead.
        (self.home / ".gitconfig").write_text(
            f'[url "{self.remotes}/"]\n\tinsteadOf = https://github.com/\n'
            "[user]\n\tname = Test\n\temail = test@example.com\n")
        self.scripts = self.directory / "scripts"
        shutil.copytree(ROOT / "scripts", self.scripts)
        self.system("os=linux wsl=1 package_manager=apt")
        for name in ("sudo", "winget.exe", "code", "curl", "wget"):
            self.stub(name)

    def system(self, values):
        """Replace the detected system."""
        (self.scripts / "platform.zsh").write_text(f"typeset -g {values} system_name=Test\n")

    def stub(self, name, body=""):
        path = self.binary / name
        path.write_text(f'#!/bin/sh\necho "{name} $*" >> "$CALL_LOG"\n{body}\n')
        path.chmod(0o755)

    def tool(self, *arguments, status=0):
        result = subprocess.run(
            [ZSH, "-f", str(self.scripts / "tool.zsh"), *arguments], text=True,
            stdin=subprocess.DEVNULL, capture_output=True, env=self.environment,
            cwd=self.home, timeout=30)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def git(self, directory, *arguments):
        return subprocess.run(
            ["git", "-C", str(directory), *arguments], check=True, text=True,
            capture_output=True, env=self.environment).stdout.strip()

    def remote(self, name, marker, *tags):
        """Create a repository with one commit per tag."""
        path = self.remotes / name
        path.mkdir(parents=True)
        self.git(path, "init", "--quiet", "--initial-branch=main")
        for tag in tags or ("",):
            self.commit(path, marker, tag)
        return path

    def commit(self, path, marker, tag=""):
        file = path / marker
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"#!/bin/sh\n# {tag}\n")
        file.chmod(0o755)
        self.git(path, "add", "--all")
        self.git(path, "commit", "--quiet", "--allow-empty", "--message", tag or "change")
        if tag:
            self.git(path, "tag", tag)

    def calls(self, prefix=""):
        lines = self.log.read_text().splitlines() if self.log.exists() else []
        return [line for line in lines if line.startswith(prefix)]


class GitToolTests(ToolTestCase):
    def test_installs_updates_and_switches_releases(self):
        remote = self.remote("pyenv/pyenv.git", "bin/pyenv", "v2.8.0", "v2.9.0")
        pyenv = self.home / ".pyenv"
        tag = lambda: self.git(pyenv, "describe", "--tags", "--exact-match")
        self.tool("install", "pyenv", "2.8.0")
        self.assertEqual(tag(), "v2.8.0")
        self.tool("install", "pyenv")
        self.assertEqual(tag(), "v2.9.0")
        self.commit(remote, "bin/pyenv", "v2.10.0")
        self.tool("install", "pyenv")
        self.assertEqual(tag(), "v2.10.0")
        self.tool("install", "pyenv", "2.8.0")
        self.assertEqual(tag(), "v2.8.0")
        self.assertIn("no release 9.9.9", self.tool("install", "pyenv", "9.9.9", status=1))
        self.assertEqual(tag(), "v2.8.0")

    def test_a_branch_checkout_follows_its_branch_until_a_release_is_chosen(self):
        remote = self.remote("romkatv/powerlevel10k.git", "powerlevel10k.zsh-theme", "v1.0.0")
        theme = self.home / ".config/zsh/oh-my-zsh/custom/themes/powerlevel10k"
        self.git(self.home, "clone", "--quiet", str(remote), str(theme))
        self.commit(remote, "powerlevel10k.zsh-theme")
        self.tool("install", "powerlevel10k")
        self.assertEqual(self.git(theme, "rev-parse", "HEAD"), self.git(remote, "rev-parse", "HEAD"))
        self.tool("install", "powerlevel10k", "1.0.0")
        self.assertEqual(self.git(theme, "describe", "--tags", "--exact-match"), "v1.0.0")

    def test_fzf_downloads_the_matching_program(self):
        self.remote("junegunn/fzf.git", "install", "v0.75.0", "v0.76.0")
        fzf = self.home / ".fzf"
        self.git(self.home, "clone", "--quiet", str(self.remotes / "junegunn/fzf.git"), str(fzf))
        (self.home / ".fzf.zsh").write_text("")
        self.tool("install", "fzf", "0.75.0")
        self.assertEqual(self.git(fzf, "describe", "--tags"), "v0.75.0")
        self.tool("uninstall", "fzf")
        self.assertFalse(fzf.exists() or (self.home / ".fzf.zsh").exists())
        self.assertEqual(self.calls("sudo"), [])

    def test_uninstall_keeps_files_added_to_oh_my_zsh(self):
        remote = self.remote("ohmyzsh/ohmyzsh.git", "oh-my-zsh.sh")
        (remote / "custom").mkdir()
        (remote / "custom/example.zsh").write_text("")
        (remote / ".gitignore").write_text("custom/*\n!custom/example.zsh\n")
        self.commit(remote, "oh-my-zsh.sh")
        folder = self.home / ".config/zsh/oh-my-zsh"
        self.tool("install", "oh-my-zsh")
        (folder / "custom/mine.zsh").write_text("alias mine=true\n")
        output = self.tool("uninstall", "oh-my-zsh")
        self.assertFalse(folder.exists())
        saved = list(folder.parent.glob("oh-my-zsh-custom-*"))
        self.assertEqual((saved[0] / "mine.zsh").read_text(), "alias mine=true\n")
        self.assertIn(str(saved[0]), output)
        self.tool("install", "oh-my-zsh")
        self.tool("uninstall", "oh-my-zsh")
        self.assertEqual(len(list(folder.parent.glob("oh-my-zsh-custom-*"))), 1)

    def test_uninstall_leaves_anything_unexpected_alone(self):
        self.remote("pyenv/pyenv.git", "bin/pyenv", "v2.9.0")
        pyenv = self.home / ".pyenv"
        pyenv.mkdir()
        (pyenv / "notes").write_text("mine\n")
        self.assertIn("doesn't look like pyenv", self.tool("uninstall", "pyenv", status=1))
        self.assertIn("not a Git checkout", self.tool("install", "pyenv", status=1))
        self.assertTrue((pyenv / "notes").exists())
        shutil.rmtree(pyenv)
        self.tool("install", "pyenv")
        (pyenv / "bin/pyenv").write_text("edited\n")
        self.assertIn("local changes", self.tool("uninstall", "pyenv", status=1))
        self.assertTrue(pyenv.exists())
        elsewhere = self.directory / "elsewhere"
        pyenv.rename(elsewhere)
        pyenv.symlink_to(elsewhere)
        self.tool("uninstall", "pyenv", status=1)
        self.assertTrue((elsewhere / "bin/pyenv").exists())


class PackageTests(ToolTestCase):
    def test_apt_tools(self):
        self.stub("apt-get", 'echo "Remv fd-find [8.3.1]"')
        self.tool("install", "fd")
        self.tool("uninstall", "fd")
        self.assertEqual(self.calls("sudo"), [
            "sudo apt-get install -y -- fd-find", "sudo apt-get remove -y -- fd-find"])

    def test_apt_uninstall_stops_when_other_packages_would_go(self):
        self.stub("apt-get", 'echo "Remv gh [2]"; echo "Remv other [1]"')
        self.assertIn("would also remove: other", self.tool("uninstall", "gh", status=1))
        self.stub("apt-get")
        self.assertIn("apt did not install gh", self.tool("uninstall", "gh", status=1))
        self.assertEqual(self.calls("sudo"), [])

    def test_windows_apps(self):
        app = "--id Git.Git --exact --source winget"
        self.tool("install", "git-windows")
        self.tool("install", "git-windows", "2.50.0")
        self.stub("winget.exe", '[ "$1" != list ]')
        self.tool("uninstall", "git-windows")
        self.tool("install", "git-windows")
        self.assertEqual([c for c in self.calls("winget") if " list " not in c], [
            f"winget.exe upgrade {app} --include-unknown",
            f"winget.exe install {app} --version 2.50.0 --force",
            f"winget.exe uninstall {app}",
            f"winget.exe install {app}",
        ])

    def test_winget_results_that_are_not_failures(self):
        for code, status, message in ((43, 0, ""), (9, 0, "Restart Windows"), (1, 1, "")):
            with self.subTest(code=code):
                self.stub("winget.exe", f'[ "$1" = list ] || exit {code}')
                self.assertIn(message, self.tool("install", "git-windows", status=status))

    def test_a_windows_app_can_still_need_its_own_uninstall_window(self):
        self.assertIn("Git for Windows is still installed",
                      self.tool("uninstall", "git-windows", status=75))
        self.stub("winget.exe", "exit 1")
        self.assertNotIn("still installed", self.tool("uninstall", "git-windows", status=1))

    def test_homebrew_tools_and_apps(self):
        self.system("os=macos wsl=0 package_manager=brew")
        for action in ("install", "uninstall"):
            self.assertIn("Homebrew was not found", self.tool(action, "fd", status=1))
        self.stub("brew", '[ "$1" != list ] || [ "$3" = "$INSTALLED" ]')
        self.tool("install", "fd")
        self.tool("install", "vscode")
        self.environment["INSTALLED"] = "xz"
        self.tool("install", "build-libraries")
        self.tool("uninstall", "fd")
        self.tool("uninstall", "chrome")
        self.assertEqual([c for c in self.calls("brew") if " list " not in c], [
            "brew install --formula fd",
            "brew install --cask visual-studio-code",
            "brew install --formula openssl@3 readline sqlite tcl-tk@8 libb2 zstd zlib pkgconf",
            "brew upgrade --formula xz",
            "brew uninstall --formula fd",
            "brew uninstall --cask google-chrome"])
        self.assertIn("can't be uninstalled", self.tool("uninstall", "homebrew", status=1))
        self.assertIn("Unknown tool", self.tool("install", "git-windows", status=2))

    def test_homebrew_runs_its_own_installer(self):
        self.system("os=macos wsl=0 package_manager=brew")
        # Save a script where curl is told to.
        self.stub("curl", 'echo "echo installer ran" >"$3"')
        self.assertIn("installer ran", self.tool("install", "homebrew"))
        self.assertIn("Homebrew/install", self.calls("curl")[0])

    def test_packages_need_a_supported_system(self):
        self.system("os=linux wsl=0 package_manager=none")
        self.assertIn("Unknown tool on Test", self.tool("install", "fd", status=2))

    def test_extensions(self):
        self.tool("install", "vscode:a.b")
        self.tool("install", "vscode:a.b", "1.2.3")
        self.tool("uninstall", "vscode:a.b")
        self.assertEqual(self.calls("code"), [
            "code --install-extension a.b --force",
            "code --install-extension a.b@1.2.3 --force",
            "code --uninstall-extension a.b"])

    def test_invalid_commands_do_nothing(self):
        for arguments in ((), ("install",), ("install", "nothing"), ("remove", "fd"),
                          ("install", "node"), ("install", "node", "--default"),
                          ("uninstall", "python"), ("install", "iterm2"),
                          ("copy-packages", "1", "2")):
            with self.subTest(arguments=arguments):
                self.assertIn("Usage:", self.tool(*arguments, status=2))
        self.assertEqual(self.calls(), [])


class NodeTests(ToolTestCase):
    def setUp(self):
        super().setUp()
        self.nvm = self.home / ".nvm"
        (self.nvm / "alias").mkdir(parents=True)
        (self.nvm / "nvm.sh").write_text(FAKE_NVM)
        self.default = self.nvm / "alias/default"

    def test_default_changes_only_when_asked_or_missing(self):
        self.tool("install", "node", "24.1.0")
        self.assertEqual(self.default.read_text(), "24.1.0\n")
        self.tool("install", "node", "26.2.0", "22.5.0")
        self.assertEqual(self.default.read_text(), "24.1.0\n")
        self.tool("install", "node", "--default", "26.2.0")
        self.assertEqual(self.default.read_text(), "26.2.0\n")

    def test_uninstalling_the_default_picks_the_newest_left(self):
        self.tool("install", "node", "26.2.0", "24.1.0", "22.5.0")
        self.tool("uninstall", "node", "26.2.0")
        self.assertEqual(self.default.read_text(), "24.1.0\n")
        self.tool("uninstall", "node", "24.1.0", "22.5.0")
        self.assertFalse(self.default.exists())

    def test_copies_packages_one_by_one(self):
        output = self.tool("copy-packages", "24.1.0", "26.2.0", "a@1", "broken@2", "@s/c@3", status=1)
        self.assertIn("Could not copy: broken@2", output)
        self.assertEqual(self.calls("nvm exec"), [
            f"nvm exec --silent 26.2.0 npm install --global {name}"
            for name in ("a@1", "broken@2", "@s/c@3")])


class PythonTests(ToolTestCase):
    def setUp(self):
        super().setUp()
        binary = self.home / ".pyenv/bin"
        binary.mkdir(parents=True)
        self.stub("pyenv", """\
global="$HOME/.pyenv/version"
case $1 in
  latest) [ "$3" != 3.99 ] && echo "$3.9" ;;
  global) [ -n "$2" ] && echo "$2" > "$global" || cat "$global" ;;
  versions) echo 3.8.1; echo 3.11.2 ;;
esac""")
        (self.binary / "pyenv").rename(binary / "pyenv")
        (self.home / ".pyenv/version").write_text("3.15.1\n")

    def test_install_keeps_the_global_version(self):
        self.tool("install", "python", "3.14")
        self.assertIn("pyenv install -s 3.14.9", self.calls())
        self.assertEqual((self.home / ".pyenv/version").read_text(), "3.15.1\n")
        self.assertIn("Update pyenv", self.tool("install", "python", "3.99", status=1))

    def test_uninstalling_the_global_version_selects_another(self):
        self.tool("uninstall", "python", "3.8.0")
        self.assertEqual((self.home / ".pyenv/version").read_text(), "3.15.1\n")
        self.tool("uninstall", "python", "3.15.1")
        self.assertEqual((self.home / ".pyenv/version").read_text(), "3.11.2\n")


if __name__ == "__main__":
    unittest.main()
