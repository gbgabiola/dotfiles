"""Drive the setup menu in a real terminal with stand-in tools."""
import fcntl
import json
import os
from pathlib import Path
import pty
import re
import select
import shutil
import struct
import tempfile
import termios
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
ZSH = shutil.which("zsh")
UP, DOWN, RIGHT, LEFT = "\x1b[A", "\x1b[B", "\x1b[C", "\x1b[D"
ENTER, ESCAPE, SPACE = "\r", "\x1b", " "
DRAWN = "\x1b[J"

# What scripts/platform.zsh finds on each system.
WSL = "os=linux wsl=1 package_manager=apt system_name='Ubuntu 24.04 LTS on WSL'"
DEBIAN = "os=linux wsl=0 package_manager=apt system_name='Debian GNU/Linux 13'"
MACOS = "os=macos wsl=0 package_manager=brew system_name='macOS 26.1'"
FEDORA = "os=linux wsl=0 package_manager=none system_name='Fedora Linux 43'"

MACHINE = """\
build-essential\t12.9\tok\t12.9\t
curl\t7.81.0\tok\t7.81.0\t
fzf\t0.76.0\tok\t0.76.0\t0.76.0 0.75.0
gh\t\tnew\t\t
build-libraries\t17 packages\tok\t\t
oh-my-zsh\tcommit 00c1411\tupdate\tnewest commit\t
powerlevel10k\t1.20.0\tupdate\t1.21.0\t1.21.0 1.20.0
nvm\t0.42.0\tok\t0.42.0\t0.42.0 0.41.0
node\t24.1.0 24.0.0 22.5.0\tupdate\t26.2.0\t26.2.0=LTS 25.9.0=EOL 24.1.0=LTS
npm-globals\t22.5.0|yarn@1.22.0;24.1.0|@scope/cli@2.0.0 nodemon@3.1.0\tsetup\t\t
pyenv\t2.9.1\tok\t2.9.1\t2.9.1
python\t3.11.3 3.8.16\tupdate\t3.15.3\t3.15.3 3.11.18 3.8.20=EOL
"""
NEW_MACHINE = """\
curl\t\tnew\t7.81.0\t
build-libraries\t\tnew\t17 of 17 missing\t
oh-my-zsh\t\tnew\tnewest commit\t
powerlevel10k\t\tnew\t1.21.0\t1.21.0
nvm\t\tnew\t0.42.0\t0.42.0
node\t\tnew\t26.2.0\t26.2.0=LTS
pyenv\t\tnew\t2.9.1\t2.9.1
python\t\tnew\t3.15.3\t3.15.3
"""


def plain(text):
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text).replace("\r\n", "\n")


@unittest.skipUnless(ZSH, "Zsh is required")
class SetupMenuTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="setup menu ")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.scripts = self.directory / "scripts"
        self.scripts.mkdir()
        for name in ("bootstrap", "menu", "installers"):
            shutil.copy(ROOT / f"scripts/{name}.zsh", self.scripts)
        shutil.copy(ROOT / "scripts/tools.tsv", self.scripts)
        self.binary = self.directory / "bin"
        self.binary.mkdir()
        self.log = self.directory / "calls"
        for name in ("sudo", "winget.exe", "code"):
            path = self.binary / name
            path.write_text(f'#!/bin/sh\necho "{name} $*" >> "$CALL_LOG"\n')
            path.chmod(0o755)
        self.write_actions()
        self.output = ""

    def write_actions(self, failing="nothing", status=1):
        """Record each action; fail those that contain the given text."""
        for name in ("tool", "ssh"):
            (self.scripts / f"{name}.zsh").write_text(
                f'print -r -- "{name} $*" >> "$CALL_LOG"\n[[ "$*" != *{failing}* ]] || exit {status}\n')

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def start(self, detected, rows=34, columns=100, system=WSL):
        (self.scripts / "platform.zsh").write_text(f"typeset -g {system}\n")
        (self.scripts / "detect.py").write_text(
            "import pathlib, sys\n"
            f"pathlib.Path(sys.argv[1], 'all.tsv').write_text({json.dumps(detected)})\n")
        environment = {
            "HOME": str(self.directory), "TERM": "xterm-256color", "LANG": "C.UTF-8",
            "PATH": f"{self.binary}:{os.environ['PATH']}", "CALL_LOG": str(self.log),
        }
        self.pid, self.terminal = pty.fork()
        if self.pid == 0:
            os.chdir(self.directory)
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
            os.execve(ZSH, [ZSH, "-f", str(self.scripts / "bootstrap.zsh")], environment)
        self.addCleanup(self.stop)
        self.read_until_drawn()

    def stop(self):
        if self.pid:
            os.kill(self.pid, 9)
            os.waitpid(self.pid, 0)
            self.pid = 0
        if self.terminal is not None:
            os.close(self.terminal)
            self.terminal = None

    def read(self, deadline):
        if not select.select([self.terminal], [], [], max(0, deadline - time.time()))[0]:
            self.fail(f"The menu stopped responding:\n{plain(self.output)[-2000:]}")
        try:
            data = os.read(self.terminal, 65536)
        except OSError:  # Linux reports a closed terminal this way.
            data = b""
        self.output += data.decode("utf-8", "replace")
        return data

    def read_until_drawn(self):
        start, deadline = len(self.output), time.time() + 15
        while DRAWN not in self.output[start:]:
            if not self.read(deadline):
                self.fail(f"The menu closed:\n{plain(self.output)[-2000:]}")

    def press(self, *keys):
        """Press keys one by one and return the last screen."""
        for key in keys:
            os.write(self.terminal, key.encode())
            self.read_until_drawn()
        return self.screen()

    def screen(self):
        return plain(self.output.split("\x1b[H")[-1])

    def finish(self, key):
        """Press the last key; return the exit status and the output after it."""
        start, deadline = len(self.output), time.time() + 15
        os.write(self.terminal, key.encode())
        while self.read(deadline):
            pass
        _, status = os.waitpid(self.pid, 0)
        self.pid = 0
        self.assertIn("\x1b[?1049l", self.output[start:], "the screen was not restored")
        self.assertIn("\x1b[?25h", self.output[start:], "the cursor was not restored")
        return os.waitstatus_to_exitcode(status), plain(self.output[start:])

    def line(self, text):
        return next(line for line in self.screen().splitlines() if text in line)

    def to_languages(self):
        self.press(ENTER, ENTER)
        self.assertIn("● Languages", self.screen())

    # --- Selecting ---

    def test_shows_installed_versions_and_selects_nothing(self):
        self.start(MACHINE)
        self.assertRegex(self.line("fzf"), r"0\.76\.0 +✓ latest")
        self.assertRegex(self.line("GitHub CLI"), r"○ .* - +not installed")
        self.assertIn("0 selected", self.screen())
        self.assertNotIn("Windows", self.screen())
        self.to_languages()
        self.assertRegex(self.line("Node.js"), r"24\.1\.0 \+2 +↑ 26\.2\.0")

    def test_quitting_or_reviewing_nothing_changes_nothing(self):
        for keys, last in (((), "q"), ((SPACE,), "\x03"), ((ENTER,) * 4, ENTER)):
            with self.subTest(last=last):
                self.start(MACHINE)
                self.press(*keys)
                status, output = self.finish(last)
                self.assertEqual(self.calls(), [])
                if last == "\x03":
                    self.assertEqual(status, 130)
                else:
                    self.assertIn("Nothing was changed.", output)
                self.stop()

    def test_a_tool_needs_its_prerequisites(self):
        self.start(NEW_MACHINE)
        self.to_languages()
        self.assertIn("needs curl", self.line("nvm"))
        self.assertIn("Select curl first, in the Tools step.", self.press(SPACE))
        self.press(LEFT, LEFT, SPACE, ENTER, ENTER, SPACE)
        self.assertIn("install", self.line("nvm"))
        self.assertIn("install", self.press(DOWN, SPACE).split("Node.js")[1].split("\n")[0])
        self.assertIn("Also deselected Node.js, which needs it.", self.press(UP, SPACE))
        self.assertIn("1 selected", self.screen())

    def test_everything_on_a_new_machine_installs_in_order(self):
        self.start(NEW_MACHINE)
        self.press("a", ENTER, "a", ENTER, "a", ENTER, ENTER)
        status, output = self.finish(ENTER)
        self.assertEqual(status, 0, output)
        self.assertEqual(self.calls(), [
            "sudo apt-get update",
            "tool install curl", "tool install build-libraries",
            "tool install oh-my-zsh", "tool install powerlevel10k",
            "tool install nvm", "tool install node 26.2.0",
            "tool install pyenv", "tool install python 3.15.3",
        ])

    def test_selecting_all_skips_tools_with_an_unknown_version(self):
        self.start(
            "git-windows\t2.50.0\tupdate\t2.51.0\t\n"
            "sublime-text\tyes\tunknown\t4.0.0\t\n")
        self.press("a")
        self.assertIn("update", self.line("Git for Windows"))
        self.assertIn("4.0.0 available", self.line("Sublime Text"))
        self.assertIn("1 selected", self.screen())
        self.press("a")
        self.assertIn("0 selected", self.screen())
        self.press(DOWN, SPACE)
        self.assertIn("update", self.line("Sublime Text"))

    # --- Systems ---

    def test_macos_installs_homebrew_before_what_needs_it(self):
        self.start(
            "homebrew\t\tnew\t\t\nfd\t\tnew\t10.5.2\t\nnvm\t\tnew\t0.42.0\t\n"
            "vscode\t\tnew\t1.151.1\t\nchrome\t159.0\tself\t159.0\t\n"
            "vlc\t3.0\tother\t3.0.24\t\n", system=MACOS)
        self.assertIn("macOS 26.1", self.screen())
        self.assertNotIn("Windows", self.screen())
        self.assertIn("Select Homebrew first", self.press(DOWN, SPACE))
        self.press(UP, SPACE, DOWN, SPACE, ENTER)
        self.assertNotIn("needs", self.line("nvm"))
        self.press(ENTER)
        self.assertIn("● Apps", self.screen())
        self.assertIn("updates itself", self.line("Chrome"))
        self.assertIn("installed another way", self.line("VLC"))
        self.press("a")
        self.assertIn("3 selected", self.screen())
        self.assertIn("can't be changed here", self.press(DOWN, DOWN, SPACE))
        self.assertNotIn("Uninstall", self.press("o"))
        self.press(ESCAPE, ENTER, ENTER)
        self.assertEqual(self.finish(ENTER)[0], 0)
        self.assertEqual(
            self.calls(), ["tool install homebrew", "tool install fd", "tool install vscode"])

    def test_an_app_that_updates_itself_can_be_uninstalled(self):
        self.start("homebrew\t7.0\tself\t\t\nchrome\t159.0\tself\t159.0\t\n", system=MACOS)
        self.assertIn("can't be uninstalled", self.press("o"))
        self.press(ESCAPE, ENTER)
        self.assertIn("updates itself", self.press(SPACE))
        self.press("o", ENTER)
        self.assertIn("uninstall", self.line("Chrome"))

    def test_native_linux_has_no_windows_step(self):
        self.start(NEW_MACHINE + "vscode\t\tnew\t\t\n", system=DEBIAN)
        self.assertIn("Debian GNU/Linux 13", self.screen())
        self.assertNotIn("Windows", self.screen())
        self.assertNotIn("Apps", self.screen())

    def test_other_distributions_keep_the_tools_that_need_no_packages(self):
        self.start(NEW_MACHINE, system=FEDORA)
        self.assertIn("can't install packages on Fedora Linux 43", self.screen())
        self.assertNotIn("Tools", self.screen().replace("Tool ", ""))
        self.press("a", ENTER, "a", ENTER, ENTER)
        self.assertEqual(self.finish(ENTER)[0], 0)
        self.assertEqual(self.calls(), [
            "tool install oh-my-zsh", "tool install powerlevel10k",
            "tool install nvm", "tool install node 26.2.0",
            "tool install pyenv", "tool install python 3.15.3"])

    # --- Versions ---

    def test_updating_node_makes_it_the_default_and_carries_packages(self):
        self.start(MACHINE)
        self.to_languages()
        self.assertIn("24.1.0 has 2 global npm packages", self.press(DOWN, SPACE))
        self.assertIn("26.2.0, new default", self.line("Node.js"))
        self.press(DOWN, SPACE)
        self.assertIn("2 packages from 24.1.0", self.line("npm packages"))
        self.press(ENTER, ENTER)
        self.assertEqual(self.finish(ENTER)[0], 0)
        self.assertEqual(self.calls(), [
            "tool install node --default 26.2.0",
            "tool copy-packages 24.1.0 26.2.0 @scope/cli@2.0.0 nodemon@3.1.0",
        ])

    def test_packages_come_from_a_chosen_version(self):
        self.start(MACHINE)
        self.to_languages()
        self.press(DOWN, SPACE, DOWN, "o")
        self.assertIn("1 package\n", self.screen())
        self.press(DOWN, ENTER, ENTER, ENTER, ENTER)
        self.finish(ENTER)
        self.assertEqual(self.calls()[-1], "tool copy-packages 22.5.0 26.2.0 yarn@1.22.0")

    def test_choosing_and_typing_versions_keeps_the_default(self):
        self.start(MACHINE)
        self.to_languages()
        screen = self.press(DOWN, "o", DOWN, ENTER)
        self.assertIn("newest LTS", screen)
        self.assertIn("no longer supported", screen)
        self.assertIn("already installed", self.press(DOWN, DOWN, SPACE))
        self.press(DOWN, ENTER, "2", "x", ".")
        self.assertIn("Use a version such as", self.press(ENTER))
        self.press("\x7f", "0", ENTER, ENTER)
        self.assertIn("install   20", self.line("Node.js"))
        self.press(ENTER, ENTER)
        self.finish(ENTER)
        self.assertEqual(self.calls(), ["tool install node 20"])

    def test_switching_a_tool_to_an_older_version(self):
        self.start(MACHINE)
        self.assertIn("Press o for more options", self.press(DOWN, DOWN, SPACE))
        self.press("o", ENTER, DOWN, SPACE, ENTER)
        self.assertIn("switch    0.75.0", self.line("fzf"))
        self.press(*[ENTER] * 4)
        self.finish(ENTER)
        self.assertEqual(self.calls()[-1], "tool install fzf 0.75.0")

    # --- Uninstalling ---

    def test_uninstalling_needs_its_own_confirmation(self):
        self.start(MACHINE)
        self.press(DOWN, DOWN, "o", DOWN, ENTER, *[ENTER] * 4)
        self.assertIn("Uninstalling can't be undone.", self.screen())
        self.press(ENTER)
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.finish("y")[0], 0)
        self.assertEqual(self.calls(), ["tool uninstall fzf"])

    def test_uninstalling_a_manager_removes_what_is_inside_first(self):
        self.start(MACHINE)
        self.to_languages()
        self.assertIn("This also removes Node.js: 3 versions.", self.press("o", DOWN, ENTER))
        self.assertIn("nvm is being uninstalled", self.press(DOWN, SPACE))
        self.press(ENTER, ENTER)
        self.finish("y")
        self.assertEqual(self.calls(), [
            "tool uninstall node 24.1.0 24.0.0 22.5.0", "tool uninstall nvm"])

    def test_old_versions_are_removed_after_the_new_one_arrives(self):
        self.start(MACHINE)
        self.to_languages()
        self.press(DOWN, SPACE, "o", DOWN, DOWN, ENTER)
        self.assertIn("This is your default.", self.press(SPACE))
        self.press(ENTER, ENTER, ENTER)
        self.finish("y")
        self.assertEqual(self.calls(), [
            "tool install node --default 26.2.0", "tool uninstall node 24.1.0"])

    def test_the_old_version_stays_when_the_new_one_fails(self):
        self.write_actions(failing="install\\ node")
        self.start(MACHINE)
        self.to_languages()
        self.press(DOWN, SPACE, DOWN, SPACE, UP, "o", DOWN, DOWN, ENTER, SPACE, ENTER, ENTER, ENTER)
        status, output = self.finish("y")
        self.assertEqual(status, 1)
        self.assertEqual(self.calls(), ["tool install node --default 26.2.0"])
        self.assertIn("Uninstall Node.js, because Node.js failed", output)

    def test_an_unfinished_uninstall_is_neither_done_nor_failed(self):
        self.write_actions(failing="uninstall", status=75)
        self.start(MACHINE)
        self.to_languages()
        self.press(DOWN, SPACE, "o", DOWN, DOWN, ENTER, SPACE, ENTER, ENTER, ENTER)
        status, output = self.finish("y")
        self.assertEqual(status, 0)
        self.assertIn("tool uninstall node 24.1.0", self.calls())
        self.assertNotIn("is uninstalled", output)
        self.assertNotIn("failed", output)

    def test_shared_tools_cannot_be_uninstalled(self):
        self.start(MACHINE)
        screen = self.press(DOWN, "o")
        self.assertIn("can't be uninstalled here", screen)
        self.assertNotIn("Uninstall\n", screen)

    # --- Display ---

    def test_fits_a_small_window(self):
        self.start(MACHINE, rows=14, columns=60)
        self.assertIn("step 1 of 5", self.screen())
        self.assertIn("more", self.screen())
        self.assertLessEqual(len(self.screen().splitlines()), 14)


if __name__ == "__main__":
    unittest.main()
