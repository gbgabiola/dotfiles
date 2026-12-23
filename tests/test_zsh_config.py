"""Load the shared Zsh configuration in an isolated home with stub tools."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ZSH = shutil.which("zsh")


@unittest.skipUnless(ZSH, "Zsh is required")
class ZshConfigTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="zsh config ")
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve() / "home"
        self.home.mkdir()
        self.zdotdir = self.home / ".config/zsh"
        self.stubs = Path(temporary.name).resolve() / "bin"
        self.stubs.mkdir()
        self.log = Path(temporary.name).resolve() / "calls"
        self.environment = {
            "HOME": str(self.home),
            "PATH": os.pathsep.join([str(self.stubs), "/usr/bin", "/bin"]),
            "TERM": "dumb",
            "CALL_LOG": str(self.log),
        }
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "sync.py")],
            env=self.environment, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def stub(self, name, body):
        path = self.stubs / name
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)

    def zsh(self, commands, setup=""):
        # Source startup files explicitly, in Zsh's order, so the test does not
        # depend on the system's /etc/zsh files.
        script = (
            setup
            + 'source "$HOME/.zshenv"\n'
            'source "$ZDOTDIR/.zshrc"\n'
            + commands
        )
        result = subprocess.run(
            [ZSH, "-f", "-c", script], cwd=self.home, env=self.environment,
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 0)
        return result.stdout.splitlines()

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_loads_without_optional_tools(self):
        output = self.zsh(
            'print -r -- "$DOTFILES" "$ZDOTDIR" "$skip_global_compinit"\n'
            "print -r -- $+functions[compdef] $ZSH_THEME \"${plugins[*]}\"\n"
            "alias ll\n"
        )
        self.assertEqual(output, [
            f"{ROOT} {self.zdotdir} 1",
            "1 robbyrussell git",
            "ll='ls -lh'",
        ])

    def test_completion_skips_directories_other_users_can_write(self):
        insecure = self.home / "shared-completions"
        insecure.mkdir()
        insecure.chmod(0o777)
        output = self.zsh(
            "print -r -- $+functions[compdef]\n",
            setup=f"fpath=({insecure} $fpath)\n",
        )
        self.assertEqual(output, ["1"])

    def test_local_overrides_run_last(self):
        (self.home / ".localrc").write_text('export EDITOR="code --wait"\nalias ll="ls -l"\n')
        output = self.zsh('print -r -- "$EDITOR"\nalias ll\n')
        self.assertEqual(output, ["code --wait", "ll='ls -l'"])

    def test_uses_only_installed_theme_and_plugins(self):
        oh_my_zsh = self.zdotdir / "oh-my-zsh"
        (oh_my_zsh / "custom/plugins/zsh-autosuggestions").mkdir(parents=True)
        theme = oh_my_zsh / "custom/themes/powerlevel10k/powerlevel10k.zsh-theme"
        theme.parent.mkdir(parents=True)
        theme.write_text("")
        (oh_my_zsh / "oh-my-zsh.sh").write_text(
            'print -r -- "$ZSH_THEME ${plugins[*]}" >> "$CALL_LOG"\n'
        )
        self.zsh("")
        self.assertEqual(self.calls(), ["powerlevel10k/powerlevel10k git zsh-autosuggestions"])

    def make_nvm(self):
        nvm = self.home / ".nvm"
        node = nvm / "versions/node/v1.2.3/bin/node"
        node.parent.mkdir(parents=True)
        node.write_text("#!/bin/sh\n")
        node.chmod(0o755)
        (nvm / "alias").mkdir()
        (nvm / "nvm.sh").write_text(
            'print -r -- "source $*" >> "$CALL_LOG"\n'
            'nvm() { print -r -- "nvm $*" >> "$CALL_LOG"; }\n'
        )
        return nvm, node

    def test_nvm_puts_the_pinned_default_on_path_without_resolving_it(self):
        nvm, node = self.make_nvm()
        loaded = ["source --no-use", "nvm use --silent default"]
        for alias, expected_calls in (("1.2.3", []), ("v1.2.3", []),
                                      ("node", loaded)):
            with self.subTest(alias=alias):
                self.log.unlink(missing_ok=True)
                (nvm / "alias/default").write_text(alias)
                output = self.zsh("command -v node || true\n")
                self.assertEqual(self.calls(), expected_calls)
                if not expected_calls:
                    self.assertEqual(output, [str(node)])

    def test_nvm_loads_once_on_first_use(self):
        nvm, _ = self.make_nvm()
        (nvm / "alias/default").write_text("1.2.3")
        self.zsh("nvm ls\nnvm current\n")
        self.assertEqual(self.calls(), ["source --no-use", "nvm ls", "nvm current"])

    def test_win_detects_and_caches_the_windows_profile(self):
        windows_home = self.home / "windows home"
        windows_home.mkdir()
        self.stub("cmd.exe", "echo cmd.exe >> \"$CALL_LOG\"\nprintf '%s\\r\\n' 'C:\\Users\\tester'\n")
        self.stub("wslpath", f'printf "%s\\n" "$1" >> "$CALL_LOG"\nprintf "%s\\n" "{windows_home}"\n')
        output = self.zsh("win && pwd\ncd / && win && pwd\n")
        self.assertEqual(output, [str(windows_home)] * 2)
        self.assertEqual(self.calls(), ["cmd.exe", "C:\\Users\\tester"])

    def test_open_uses_each_systems_own_command(self):
        self.stub("xdg-open", "")
        for system, expected in (
            ("OSTYPE=linux-gnu WSL_DISTRO_NAME=Ubuntu", "open=explorer.exe"),
            ("OSTYPE=linux-gnu WSL_DISTRO_NAME=", "open=xdg-open"),
            ("OSTYPE=darwin25.0 WSL_DISTRO_NAME=", "no alias"),
        ):
            with self.subTest(system=system):
                output = self.zsh("alias open || print 'no alias'\n", setup=f"{system}\n")
                self.assertEqual(output, [expected])

    def test_pnpm_is_found_in_its_macos_folder(self):
        (self.home / "Library/pnpm").mkdir(parents=True)
        self.assertEqual(
            self.zsh('print -rl -- "$PNPM_HOME" "$path[1]"\n'),
            [f"{self.home}/Library/pnpm", f"{self.home}/Library/pnpm/bin"])

    def test_fuzzy_cd_stays_put_when_cancelled(self):
        target = self.home / "project with spaces"
        target.mkdir()
        self.stub("fd", f'printf "%s\\n" "{target}"\n')
        self.stub("fzf", 'cat >/dev/null\n[ -n "$PICK" ] || exit 130\nprintf "%s\\n" "$PICK"\n')
        output = self.zsh(
            "cd /tmp; s; pwd\n"
            f"export PICK='{target}'; s; pwd\n"
        )
        self.assertEqual(output, ["/tmp", str(target)])

    def test_cpwd_copies_the_directory_without_a_newline(self):
        output = self.zsh(
            'clipcopy() { print -rn -- "[$(cat)]" }\n'
            "cd /tmp && cpwd\n"
        )
        self.assertEqual(output, ["[/tmp]"])

    def test_functions_load_when_an_alias_has_the_same_name(self):
        # oh-my-zsh sources $ZSH_CUSTOM/*.zsh, where older setups defined win.
        oh_my_zsh = self.zdotdir / "oh-my-zsh"
        oh_my_zsh.mkdir()
        (oh_my_zsh / "oh-my-zsh.sh").write_text("alias win='cd /tmp'\n")
        output = self.zsh("print -r -- ${(k)functions[(I)(win|s|cpwd)]}\n")
        self.assertEqual(sorted(output[0].split()), ["cpwd", "s", "win"])

    def test_version_managers_start_without_running_their_init(self):
        for tool in ("pyenv", "rbenv"):
            (self.home / f".{tool}/shims").mkdir(parents=True)
            executable = self.home / f".{tool}/bin/{tool}"
            executable.parent.mkdir()
            executable.write_text(
                f'#!/bin/sh\nprintf "{tool} %s\\n" "$*" >> "$CALL_LOG"\n'
                'if [ "$1" = init ]; then echo "rbenv() { echo shell-integration; }"; fi\n'
            )
            executable.chmod(0o755)
        output = self.zsh(
            'print -r -- "${path[1,4]}"\n'
            '[[ -e $CALL_LOG ]] && print "ran at startup" || print "nothing ran at startup"\n'
            "rbenv version\nrbenv version\n"
        )
        home = self.home
        self.assertEqual(output, [
            f"{home}/.rbenv/shims {home}/.rbenv/bin {home}/.pyenv/shims {home}/.pyenv/bin",
            "nothing ran at startup",
            "shell-integration", "shell-integration",
        ])
        self.assertEqual(self.calls(), ["rbenv init - --no-rehash zsh"])

    def test_dotup_runs_the_checkout_updater_from_anywhere(self):
        checkout = self.home / "dotfiles checkout"
        (checkout / "scripts").mkdir(parents=True)
        (checkout / "scripts/update.zsh").write_text(
            'print -r -- "update ${0:A:h:h} $PWD" >> "$CALL_LOG"\n'
        )
        elsewhere = self.home / "elsewhere"
        elsewhere.mkdir()
        self.zsh(f'cd "{elsewhere}"\neval dotup\n', setup=f'export DOTFILES="{checkout}"\n')
        self.assertEqual(self.calls(), [f"update {checkout} {elsewhere}"])


if __name__ == "__main__":
    unittest.main()
