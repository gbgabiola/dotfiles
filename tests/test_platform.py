"""Check system detection and the installer's hints on simulated systems."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ZSH = shutil.which("zsh")

UBUNTU = 'PRETTY_NAME="Ubuntu 24.04 LTS"\nID=ubuntu\nID_LIKE=debian\n'
MINT = 'PRETTY_NAME="Linux Mint 22"\nID=linuxmint\nID_LIKE="ubuntu debian"\n'
DEBIAN = 'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nID=debian\n'
FEDORA = 'PRETTY_NAME="Fedora Linux 43"\nID=fedora\n'
WSL_KERNEL = "6.6.87.2-microsoft-standard-WSL2\n"


class PlatformTestCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="platform ")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.binary = self.directory / "bin"
        self.binary.mkdir()

    def stub(self, name, body):
        path = self.binary / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)


@unittest.skipUnless(ZSH, "Zsh is required")
class DetectPlatformTests(PlatformTestCase):
    def detect(self, ostype, release="", kernel="6.8.0-generic\n"):
        (self.directory / "os-release").write_text(release)
        (self.directory / "osrelease").write_text(kernel)
        self.stub("sw_vers", "echo 26.1")
        result = subprocess.run(
            [ZSH, "-f", "-c",
             'source "$1"; detect_platform "$2" "$3/os-release" "$3/osrelease"\n'
             'print -rl -- $os $wsl $package_manager "$system_name"\n'
             "install_hint 'apt command' 'mac command'\n",
             "zsh", str(ROOT / "scripts/platform.zsh"), ostype, str(self.directory)],
            env={"PATH": f"{self.binary}:/usr/bin:/bin"}, capture_output=True,
            text=True, timeout=10)
        self.assertEqual(result.stderr, "")
        return result.stdout.splitlines()

    def test_debian_based_systems_use_apt(self):
        for release, name in (
            (UBUNTU, "Ubuntu 24.04 LTS"), (MINT, "Linux Mint 22"),
            (DEBIAN, "Debian GNU/Linux 13 (trixie)"),
        ):
            with self.subTest(name=name):
                self.assertEqual(
                    self.detect("linux-gnu", release),
                    ["linux", "0", "apt", name, "Install it with: apt command"])

    def test_wsl_is_named(self):
        self.assertEqual(
            self.detect("linux-gnu", UBUNTU, WSL_KERNEL)[:4],
            ["linux", "1", "apt", "Ubuntu 24.04 LTS on WSL"])

    def test_macos_uses_homebrew(self):
        self.assertEqual(
            self.detect("darwin25.0"),
            ["macos", "0", "brew", "macOS 26.1", "Install it with: mac command"])

    def test_other_systems_are_named_without_a_package_manager(self):
        self.assertEqual(
            self.detect("linux-gnu", FEDORA),
            ["linux", "0", "none", "Fedora Linux 43",
             "Install it with your system's package manager."])
        self.assertEqual(self.detect("linux-musl")[:4], ["linux", "0", "none", "Linux"])
        self.assertEqual(self.detect("freebsd15.0")[:4], ["other", "0", "none", "freebsd15.0"])

    def test_missing_details_do_not_stop_a_strict_script(self):
        for ostype, name in (("darwin25.0", "macOS"), ("linux-gnu", "Linux")):
            with self.subTest(ostype=ostype):
                result = subprocess.run(
                    [ZSH, "-f", "-c",
                     'set -eu; source "$1"; detect_platform "$2" /missing /missing\n'
                     'print -r -- "$system_name"',
                     "zsh", str(ROOT / "scripts/platform.zsh"), ostype],
                    env={"PATH": str(self.binary)}, capture_output=True,
                    text=True, timeout=10)
                self.assertEqual((result.returncode, result.stdout.strip()), (0, name),
                                 result.stderr)


class InstallerHintTests(PlatformTestCase):
    def install(self, system, *commands):
        """Run install.sh on a simulated system without Python."""
        self.stub("uname", f"echo {system}")
        for name in commands:
            self.stub(name, "exit 0")
        return subprocess.run(
            [shutil.which("bash"), str(ROOT / "install.sh")],
            env={"PATH": str(self.binary)}, capture_output=True, text=True, timeout=10)

    def test_missing_python_hint_fits_the_system(self):
        for system, commands, hint in (
            ("Darwin", (), "xcode-select --install"),
            ("Linux", (), "your system's package manager"),
            ("Linux", ("apt-get",), "sudo apt install python3"),
        ):
            with self.subTest(system=system, commands=commands):
                result = self.install(system, *commands)
                self.assertEqual(result.returncode, 1)
                self.assertIn(hint, result.stderr)

    def test_windows_shells_are_sent_to_the_windows_setup(self):
        for system in ("MINGW64_NT-10.0-26100", "MSYS_NT-10.0", "CYGWIN_NT-10.0"):
            with self.subTest(system=system):
                result = self.install(system, "python3")
                self.assertEqual(result.returncode, 1)
                self.assertIn("setup.ps1", result.stderr)
                self.assertIn("inside WSL", result.stderr)


if __name__ == "__main__":
    unittest.main()
