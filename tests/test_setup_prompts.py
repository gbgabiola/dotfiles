"""Check the per-tool setup prompts with stub commands; nothing is installed."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ZSH = shutil.which("zsh")


@unittest.skipUnless(ZSH, "Zsh is required")
class SetupPromptTestCase(unittest.TestCase):
    """Run scripts with only stubs and basic utilities on PATH."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="setup prompts ")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.home = self.directory / "home"
        self.home.mkdir()
        self.binary = self.directory / "bin"
        self.binary.mkdir()
        for name in ("cat", "chmod", "mkdir", "mktemp", "rm", "sed", "sh", "tr"):
            (self.binary / name).symlink_to(shutil.which(name))
        self.log = self.directory / "calls"
        self.environment = {
            "HOME": str(self.home), "PATH": str(self.binary),
            "CALL_LOG": str(self.log),
        }

    def stub(self, name, body=""):
        path = self.binary / name
        path.write_text(
            f'#!/bin/sh\nprintf "%s\\n" "{name} $*" >> "$CALL_LOG"\n{body}\n'
        )
        path.chmod(0o755)

    def run_script(self, script, answers, *arguments):
        return subprocess.run(
            [ZSH, str(script), *arguments], input=answers, text=True,
            capture_output=True, env=self.environment, cwd=self.home, timeout=20,
        )

    def calls(self, prefix=""):
        lines = self.log.read_text().splitlines() if self.log.exists() else []
        return [line for line in lines if line.startswith(prefix)]


class AptSetupTests(SetupPromptTestCase):
    script = ROOT / "scripts/apt.zsh"

    def setUp(self):
        super().setUp()
        self.stub("apt-get")
        self.stub("dpkg", "echo amd64")
        self.stub("dpkg-query", "exit 1")
        # Swallow piped input so writing the apt source can't fail.
        self.stub("sudo", 'if [ "$1" = tee ]; then cat >/dev/null; fi')
        self.stub("wget")

    def stub_policy(self, candidate, *outdated):
        """Mark every package installed at 1.0, with a newer one for some."""
        self.stub("dpkg-query", "printf installed")
        self.stub("apt-cache", (
            f"case ' {' '.join(outdated)} ' in *\" $2 \"*) new={candidate} ;; "
            '*) new=1.0 ;; esac\n'
            'printf "%s:\\n  Installed: 1.0\\n  Candidate: %s\\n  Version table:\\n" '
            '"$2" "$new"'
        ))

    def test_skipping_everything_never_uses_sudo(self):
        result = self.run_script(self.script, "\n" * 7)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("[y/N]"), 7)
        self.assertEqual(self.calls("sudo"), [])

    def test_chosen_tools_install_together(self):
        result = self.run_script(self.script, "n\nn\ny\nn\nyes\nn\nn\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls("sudo"), [
            "sudo apt-get update", "sudo apt-get install -y -- curl fzf",
        ])

    def test_running_out_of_answers_installs_nothing(self):
        result = self.run_script(self.script, "n\ny\ny\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("No answer received", result.stderr)
        self.assertEqual(self.calls("sudo"), [])

    def test_current_tools_are_not_offered(self):
        self.stub_policy("2.0")
        self.stub("gh")
        result = self.run_script(self.script, "n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("Up to date"), 6)
        self.assertEqual(self.calls("sudo"), [])

    def test_only_outdated_packages_are_updated(self):
        self.stub_policy("2.0", "gh", "libssl-dev")
        self.stub("gh")
        result = self.run_script(self.script, "y\ny\ny\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Update GitHub CLI?", result.stdout)
        self.assertEqual(self.calls("sudo"), [
            "sudo apt-get update", "sudo apt-get install -y -- libssl-dev gh",
        ])

    def test_tools_from_elsewhere_are_kept(self):
        self.stub("curl")
        result = self.run_script(self.script, "n\n" * 6)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Already installed: curl", result.stdout)

    def test_github_cli_adds_its_repository_first(self):
        result = self.run_script(self.script, "n\n" * 6 + "y\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.calls("sudo")
        self.assertIn("githubcli-archive-keyring.gpg", calls[0])
        self.assertEqual(calls[1:], [
            "sudo tee /etc/apt/sources.list.d/github-cli.list",
            "sudo apt-get update", "sudo apt-get install -y gh",
        ])


class WindowsSetupTests(SetupPromptTestCase):
    script = ROOT / "scripts/windows.zsh"

    def setUp(self):
        super().setUp()
        source = json.loads((ROOT / "windows/winget.json").read_text())
        self.offered = [
            package["PackageIdentifier"]
            for package in source["Sources"][0]["Packages"]
            if package["PackageIdentifier"]
            not in ("Microsoft.WSL", "Canonical.Ubuntu")
        ]
        self.stub("wslpath", 'printf "%s\\n" "$2"')
        self.stub_winget("Git.Git")

    def stub_winget(self, *installed, status=0, upgrades=""):
        lines = "\n".join(f'"PackageIdentifier" : "{app}"' for app in installed)
        self.stub("winget.exe", (
            'if [ "$1" = export ]; then\n'
            '  for output; do :; done\n'
            '  output=$(printf "%s" "$output" | sed "s/\\\\\\\\/\\//")\n'
            f"  printf '%s' '{lines}' > \"$output\"; exit 0\n"
            'elif [ "$1 $2" = "upgrade --source" ]; then\n'
            f"  printf '%s\\r\\n' 'Name Id Version Available' '{upgrades}'; exit 0\n"
            f"fi\nexit {status}"
        ))

    def installs(self):
        return self.calls("winget.exe install")

    def test_declining_installs_nothing(self):
        result = self.run_script(self.script, "n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [])

    def test_asks_about_each_missing_app(self):
        missing = [app for app in self.offered if app != "Git.Git"]
        answers = "".join(
            "y\n" if app == "Google.Chrome" else "n\n" for app in missing
        )
        result = self.run_script(self.script, "y\n" + answers)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Up to date: Git.Git", result.stdout)
        for app in missing:
            self.assertIn(f"Install {app}?", result.stdout)
        self.assertNotIn("Canonical.Ubuntu", result.stdout)
        self.assertEqual(self.installs(), [
            "winget.exe install --id Google.Chrome --exact --source winget",
        ])

    def test_outdated_apps_are_updated_only_when_accepted(self):
        self.stub_winget(
            *self.offered, upgrades="Git for You  Git.Git  1.0  2.0")
        for answer, count in (("n\n", 0), ("y\n", 1)):
            with self.subTest(answer=answer):
                result = self.run_script(self.script, "y\n" + answer)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Update Git.Git to 2.0?", result.stdout)
                self.assertEqual(result.stdout.count("[y/N]"), 2)
                self.assertEqual(
                    self.calls("winget.exe upgrade --id"),
                    ["winget.exe upgrade --id Git.Git --exact --source winget"]
                    * count,
                )

    def test_a_failed_app_does_not_block_the_others(self):
        self.stub_winget(*self.offered[2:], status=1)
        result = self.run_script(self.script, "y\ny\ny\n")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(self.installs()), 2)
        self.assertIn(", ".join(self.offered[:2]), result.stderr)

    def test_unreadable_app_list_installs_nothing(self):
        self.stub("winget.exe", "exit 1")
        result = self.run_script(self.script, "y\n" + "y\n" * 12)
        self.assertEqual(result.returncode, 1)
        self.assertIn("could not list", result.stderr)
        self.assertEqual(self.installs(), [])


class PythonSetupTests(SetupPromptTestCase):
    script = ROOT / "scripts/python.zsh"

    def stub_pyenv(self, installed=False, versions=""):
        self.stub("pyenv", (
            'case $1 in\n'
            'latest) echo "$3.1" ;;\n'
            f'prefix) exit {0 if installed else 1} ;;\n'
            f'versions) printf "%s\\n" {versions} ;;\n'
            'esac'
        ))

    def test_declining_pyenv_skips_python(self):
        self.stub("git")
        result = self.run_script(self.script, "n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [])
        self.assertIn("Skipping Python", result.stdout)

    def test_python_is_built_only_when_accepted(self):
        self.stub_pyenv()
        for answer, builds in (("n\n", []), ("y\n", ["pyenv install -s 3.14.1"])):
            with self.subTest(answer=answer):
                result = self.run_script(self.script, answer, "3.14")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.calls("pyenv install"), builds)

    def test_installed_python_is_not_offered(self):
        self.stub_pyenv(installed=True)
        result = self.run_script(self.script, "", "3.14")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Up to date: Python 3.14.1", result.stdout)

    def test_each_installed_version_is_checked_for_a_newer_patch(self):
        (self.binary / "sort").symlink_to(shutil.which("sort"))
        self.stub_pyenv(versions="3.8.0 3.11.0 3.11.0/envs/app 2.7.18")
        result = self.run_script(self.script, "n\ny\nn\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Python 3.8.1 next to 3.8.0?", result.stdout)
        self.assertIn("Python 3.11.1 next to 3.11.0?", result.stdout)
        self.assertEqual(result.stdout.count("[y/N]"), 3)
        self.assertEqual(
            self.calls("pyenv install"), ["pyenv install -s 3.11.1"])


class GitUpdateTests(SetupPromptTestCase):
    """Update real checkouts from a local repository."""

    def setUp(self):
        super().setUp()
        (self.binary / "git").symlink_to(shutil.which("git"))
        self.origin = self.directory / "origin"
        self.git("init", "--quiet", "--initial-branch=main", self.origin)
        self.release("v1.9.0")
        self.script = self.directory / "update.zsh"
        self.script.write_text(
            f'set -e\nsource "{ROOT}/scripts/prompt.zsh"\n'
            'offer_git_update tool "$1"\nprint "updated=$updated"\n'
        )

    def git(self, *arguments):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
             "-c", "commit.gpgSign=false", "-c", "tag.gpgSign=false",
             *map(str, arguments)],
            check=True, text=True, capture_output=True,
        ).stdout.strip()

    def release(self, tag):
        self.git("-C", self.origin, "commit", "--quiet", "--allow-empty", "-m", tag)
        self.git("-C", self.origin, "tag", tag)

    def clone(self, *arguments):
        target = self.directory / "checkout"
        self.git("clone", "--quiet", *arguments, f"file://{self.origin}", target)
        return target

    def head(self, checkout):
        return self.git("-C", checkout, "rev-parse", "HEAD")

    def update(self, checkout, answers):
        result = self.run_script(self.script, answers, str(checkout))
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_release_checkout_moves_to_the_newest_release(self):
        checkout = self.clone("--depth", "1", "--branch", "v1.9.0")
        self.assertIn("Up to date: tool v1.9.0", self.update(checkout, "").stdout)
        for tag in ("v1.10.0", "v2.0.0-beta1", "nightly"):
            self.release(tag)
        before = self.head(checkout)
        self.assertIn("updated=0", self.update(checkout, "n\n").stdout)
        self.assertEqual(self.head(checkout), before)
        result = self.update(checkout, "y\n")
        self.assertIn("from v1.9.0 to v1.10.0?", result.stdout)
        self.assertIn("updated=1", result.stdout)
        self.assertEqual(
            self.git("-C", checkout, "describe", "--tags"), "v1.10.0")

    def test_branch_checkout_pulls_its_branch(self):
        checkout = self.clone()
        self.assertIn("Up to date: tool", self.update(checkout, "").stdout)
        self.release("v1.10.0")
        self.assertIn("updated=1", self.update(checkout, "y\n").stdout)
        self.assertEqual(self.head(checkout), self.head(self.origin))

    def test_unreachable_origin_is_reported_without_asking(self):
        for arguments in ((), ("--branch", "v1.9.0")):
            with self.subTest(arguments=arguments):
                checkout = self.clone(*arguments)
                self.git("-C", checkout, "remote", "set-url", "origin",
                         self.directory / "missing")
                result = self.update(checkout, "")
                self.assertIn("Could not check tool", result.stderr)
                shutil.rmtree(checkout)


class SshSetupTests(SetupPromptTestCase):
    script = ROOT / "scripts/ssh.zsh"
    personal = ("y", "Test User", "me@example.com")

    def setUp(self):
        super().setUp()
        for name in ("cp", "git", "grep"):
            (self.binary / name).symlink_to(shutil.which(name))
        self.stub("ssh")
        self.stub("ssh-keygen", (
            'while [ "$1" != -f ]; do shift; done\n'
            'echo private > "$2"; echo "public $2" > "$2.pub"'
        ))
        self.ssh = self.home / ".ssh"

    def run_ssh(self, *answers):
        result = self.run_script(self.script, "".join(f"{a}\n" for a in answers))
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def git(self, *arguments, folder=None):
        return subprocess.run(
            ["git", *arguments], cwd=folder or self.home, env=self.environment,
            text=True, capture_output=True, check=True,
        ).stdout.strip()

    def test_declining_changes_nothing(self):
        self.run_ssh("n")
        self.assertEqual(list(self.home.iterdir()), [])

    def test_existing_config_is_kept_below_the_include(self):
        self.ssh.mkdir()
        original = "Host old\n  HostName example.com\n"
        (self.ssh / "config").write_text(original)
        self.run_ssh(*self.personal, "y", "", "n", "n")
        self.assertEqual(
            (self.ssh / "config").read_text(),
            "Include config.d/*.conf\n\n" + original)
        self.assertEqual((self.ssh / "config.backup").read_text(), original)
        self.assertIn(
            f'IdentityFile "{self.ssh}/id_ed25519"',
            (self.ssh / "config.d/github.com.conf").read_text())

    def test_configured_personal_host_is_not_offered(self):
        self.ssh.mkdir()
        (self.ssh / "config").write_text("Host github.com\n  User git\n")
        result = self.run_ssh(*self.personal, "n")
        self.assertIn("Already set up: SSH settings for github.com", result.stdout)
        self.assertEqual(self.calls("ssh-keygen"), [])
        self.assertFalse((self.ssh / "config.d").exists())

    def test_organizations_get_their_own_key_and_identity(self):
        self.run_ssh(
            *self.personal, "n",
            "y", "acme", "", "dev@acme.test", "y", "", "Acme-Inc", "", "y", "n",
            "y", "other", "~/other", "dev@other.test", "y", "gitlab.com", "", "",
            "n", "n",
            "n",
        )
        for folder, email in (
            ("dev/work/acme", "dev@acme.test"), ("other", "dev@other.test"),
            ("elsewhere", "me@example.com"),
        ):
            repository = self.home / folder / "repo"
            self.git("init", "--quiet", str(repository))
            self.assertEqual(self.git("config", "user.email", folder=repository), email)
        for url, expected in (
            ("git@github.com:Acme-Inc/app", "git@github.com-acme:Acme-Inc/app"),
            ("gh:Acme-Inc/app", "git@github.com-acme:Acme-Inc/app"),
            ("git@github.com:me/app", "git@github.com:me/app"),
            ("git@gitlab.com:other/app", "git@gitlab.com-other:other/app"),
        ):
            self.assertEqual(self.git("ls-remote", "--get-url", url), expected)
        acme = self.home / "dev/work/acme/repo"
        self.assertEqual(
            self.git("config", "user.signingKey", folder=acme),
            f"{self.ssh}/id_acme.pub")
        self.assertNotIn(
            "gpgsign", self.git("config", "--list", folder=self.home / "other/repo"))

    def test_azure_devops_uses_rsa_and_its_url_layout(self):
        self.run_ssh(
            *self.personal, "n",
            "y", "az", "", "dev@az.test", "y", "ssh.dev.azure.com", "AzCo", "",
            "n", "n", "n",
        )
        self.assertIn("-t rsa -b 4096", self.calls("ssh-keygen")[0])
        self.assertEqual(
            self.git("ls-remote", "--get-url", "git@ssh.dev.azure.com:v3/AzCo/P/r"),
            "git@ssh.dev.azure.com-az:v3/AzCo/P/r")

    def test_existing_key_is_reused(self):
        self.ssh.mkdir()
        (self.ssh / "id_work").write_text("keep me\n")
        self.run_ssh(
            *self.personal, "n",
            "y", "acme", "", "dev@acme.test", "y", "", "", "~/.ssh/id_work",
            "n", "n", "n",
        )
        self.assertEqual(self.calls("ssh-keygen"), [])
        self.assertEqual((self.ssh / "id_work").read_text(), "keep me\n")

    def test_rerun_changes_nothing(self):
        organization = ("y", "acme", "")
        self.run_ssh(
            *self.personal, "y", "", "n",
            *organization, "dev@acme.test", "y", "", "", "", "n", "n", "n",
        )

        def snapshot():
            return {
                path: path.read_text()
                for path in self.home.rglob("*") if path.is_file()
            }

        before = snapshot()
        self.run_ssh("y", *organization, "y", "", "", "n")
        self.assertEqual(snapshot(), before)

    def test_invalid_answers_are_asked_again(self):
        result = self.run_ssh(
            "y", "Test User", "not an email", "me@example.com", "n",
            "y", "../bad", "acme", "", "dev@acme.test", "n", "n",
        )
        self.assertEqual(result.stdout.count("not a valid answer"), 2)

    def test_private_files_are_not_readable_by_others(self):
        self.run_ssh(*self.personal, "y", "", "n", "n")
        for path in (self.ssh, self.ssh / "config", self.ssh / "config.d/github.com.conf"):
            self.assertEqual(path.stat().st_mode & 0o077, 0, path)


class BootstrapTests(SetupPromptTestCase):
    def setUp(self):
        super().setUp()
        (self.binary / "zsh").symlink_to(ZSH)
        self.scripts = self.directory / "scripts"
        self.scripts.mkdir()
        shutil.copy(ROOT / "scripts/bootstrap.zsh", self.scripts)
        self.system("os=linux wsl=0 package_manager=apt")
        for name in ("apt", "zsh", "nodejs", "python", "windows", "vscode",
                     "ssh"):
            self.write_step(name)

    def system(self, values):
        (self.scripts / "platform.zsh").write_text(f"typeset -g {values} system_name=Test\n")

    def write_step(self, name, status=0):
        (self.scripts / f"{name}.zsh").write_text(
            f'print {name} >> "$CALL_LOG"\nexit {status}\n'
        )

    def test_runs_every_step_and_offers_windows_apps_on_wsl_only(self):
        script = self.scripts / "bootstrap.zsh"
        result = self.run_script(script, "")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.calls(), ["apt", "zsh", "nodejs", "python", "vscode", "ssh"])
        self.log.unlink()
        self.system("os=linux wsl=1 package_manager=apt")
        self.stub("winget.exe")
        self.run_script(script, "")
        self.assertEqual(
            self.calls(),
            ["apt", "zsh", "nodejs", "python", "windows", "vscode", "ssh"])

    def test_package_tools_are_left_out_without_apt(self):
        for manager, message in (("brew", "need the menu"),
                                 ("none", "can't install packages on Test")):
            with self.subTest(manager=manager):
                self.system(f"os=other wsl=0 package_manager={manager}")
                result = self.run_script(self.scripts / "bootstrap.zsh", "")
                self.assertIn(message, result.stdout)
                self.assertEqual(self.calls(), ["zsh", "nodejs", "python", "vscode", "ssh"])
                self.log.unlink()

    def test_a_failed_step_is_reported_and_the_rest_still_run(self):
        self.write_step("nodejs", status=1)
        result = self.run_script(self.scripts / "bootstrap.zsh", "")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.calls()[-1], "ssh")
        self.assertIn("Node.js: zsh scripts/nodejs.zsh", result.stderr)
        self.assertNotIn("python.zsh", result.stderr)


if __name__ == "__main__":
    unittest.main()
