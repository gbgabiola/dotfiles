"""Check version detection with stand-in commands and downloads."""
import importlib.util
import json
from pathlib import Path
import plistlib
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("detect", ROOT / "scripts/detect.py")
detect = importlib.util.module_from_spec(spec)
spec.loader.exec_module(detect)


class DetectTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.commands = {}
        self.downloads = {}
        for name, value in {
            "run": lambda *command: self.commands.get(" ".join(command), ""),
            "fetch": lambda url, *_: self.downloads.get(url),
        }.items():
            patcher = mock.patch.object(detect, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def which(self, *found):
        return mock.patch.object(detect.shutil, "which", lambda name: name in found or None)

    def test_versions_compare_by_number(self):
        self.assertEqual(detect.compare("0.9.0", "0.10.0"), "update")
        self.assertEqual(detect.compare("0.10.0", "0.9.0"), "ok")
        self.assertEqual(detect.compare("", "1.0"), "new")
        self.assertEqual(detect.compare("1.0", ""), "unknown")

    def test_apt_tools(self):
        self.commands["apt-cache policy curl"] = (
            "curl:\n  Installed: 1:7.81.0-1ubuntu1\n  Candidate: 1:7.82.0-1ubuntu1")
        self.assertEqual(
            detect.apt_tool("curl", "curl"), [("curl", "7.81.0", "update", "7.82.0", "")])
        self.commands["apt-cache policy gh"] = "gh:\n  Installed: (none)\n  Candidate: 2.4.0"
        with self.which():
            self.assertEqual(detect.apt_tool("gh", "gh", "gh"), [("gh", "", "new", "", "")])
        with self.which("gh"):
            self.assertEqual(detect.apt_tool("gh", "gh", "gh"), [("gh", "yes", "unknown", "", "")])

    def test_missing_build_libraries_are_counted(self):
        self.commands["dpkg-query -W -f=${db:Status-Status} make"] = "installed"
        self.assertEqual(
            detect.build_libraries(["make", "tk-dev"]),
            [("build-libraries", "", "new", "1 of 2 missing", "")])
        self.assertEqual(detect.build_libraries(["make"])[0][2], "ok")

    def git_checkout(self, **answers):
        checkout = self.directory / "nvm"
        (checkout / ".git").mkdir(parents=True)
        self.commands[f"git ls-remote --tags --refs --sort=-v:refname {detect.GIT_TOOLS['nvm']}"] = (
            "a\trefs/tags/v0.42.0\nb\trefs/tags/v0.41.0\nc\trefs/tags/v0.41.0-rc.1")
        for command, answer in answers.items():
            self.commands[f"git -C {checkout} {command}"] = answer
        return detect.git_tool("nvm", checkout)[0]

    def test_a_release_checkout_is_compared_with_the_newest_release(self):
        self.assertEqual(
            self.git_checkout(**{"describe --tags --exact-match": "v0.41.0"}),
            ("nvm", "0.41.0", "update", "0.42.0", "0.42.0 0.41.0"))

    def test_a_branch_checkout_is_compared_with_its_branch(self):
        answers = {
            "rev-parse --short HEAD": "abc", "symbolic-ref -q --short HEAD": "main",
            "ls-remote origin refs/heads/main": "newer\trefs/heads/main",
            "rev-list --max-count=1000 HEAD": "abc\nolder",
        }
        self.assertEqual(self.git_checkout(**answers)[1:4], ("commit abc", "update", "newest commit"))

    def test_git_tools_that_are_missing_or_installed_another_way(self):
        self.assertEqual(detect.git_tool("nvm", self.directory / "none")[0][1:3], ("", "new"))
        self.assertEqual(detect.git_tool("nvm", self.directory)[0][1:4], ("yes", "unknown", ""))

    def node_directory(self, default, *versions):
        for version in versions:
            (self.directory / f"versions/node/v{version}/bin").mkdir(parents=True)
            (self.directory / f"versions/node/v{version}/bin/node").touch()
        (self.directory / "alias/lts").mkdir(parents=True)
        (self.directory / "alias/default").write_text(default)
        (self.directory / "alias/lts/*").write_text("lts/krypton")
        (self.directory / "alias/lts/krypton").write_text("v24.2.0")

    def test_node_versions(self):
        self.node_directory("24", "26.1.0", "24.2.0", "24.10.0")
        self.downloads[detect.NODE_RELEASES] = [
            {"version": "v27.0.0", "lts": False}, {"version": "v26.2.0", "lts": "A"},
            {"version": "v26.1.0", "lts": "A"}, {"version": "v18.1.0", "lts": "B"}]
        self.downloads[detect.NODE_SCHEDULE] = {"v18": {"end": "2025-04-30"}}
        self.assertEqual(detect.node(self.directory), [
            ("node", "24.10.0 26.1.0 24.2.0", "update", "26.2.0", "27.0.0 26.2.0=LTS 18.1.0=EOL")])

    def test_nvm_default_aliases(self):
        self.node_directory("lts/*", "26.1.0", "24.2.0")
        self.assertEqual(detect.nvm_default(self.directory, ["26.1.0", "24.2.0"]), "24.2.0")
        for alias, expected in (("node", "26.1.0"), ("v24.2.0", "24.2.0"), ("2", "")):
            (self.directory / "alias/default").write_text(alias)
            self.assertEqual(
                detect.nvm_default(self.directory, ["26.1.0", "24.2.0"]), expected, alias)

    def test_global_packages_leave_out_npm_and_links(self):
        root = self.directory / "versions/node/v24.2.0/lib/node_modules"
        for name in ("npm", "nodemon", "@scope/cli"):
            (root / name).mkdir(parents=True)
            (root / name / "package.json").write_text(json.dumps({"version": "1.2.3"}))
        (root / "linked").symlink_to(root / "nodemon")
        self.assertEqual(
            detect.global_packages(self.directory), "24.2.0|@scope/cli@1.2.3 nodemon@1.2.3")

    def test_python_offers_what_the_installed_pyenv_can_build(self):
        definitions = self.directory / "plugins/python-build/share/python-build"
        definitions.mkdir(parents=True)
        for name in ("3.15.0", "3.15.3", "3.15-dev", "3.9.2", "2.7.18", "3.16.0a1"):
            (definitions / name).touch()
        for name in ("3.9.1", "3.11.3"):
            (self.directory / "versions" / name).mkdir(parents=True)
        (self.directory / "version").write_text("3.9.1\n")
        self.downloads[detect.PYTHON_SCHEDULE] = {"3.9": {"status": "end-of-life"}}
        self.assertEqual(detect.python(self.directory), [
            ("python", "3.9.1 3.11.3", "update", "3.15.3", "3.15.3 3.9.2=EOL")])

    def test_windows_apps(self):
        self.commands["winget.exe list --source winget"] = (
            "Name          Id           Version  Available\n"
            "---------------------------------------------\n"
            "Git           Git.Git      2.50.0   2.51.0\n"
            "7-Zip 26 (x64) 7zip.7zip   26.06\n"
            "Sublime Text  Sub.Text     Unknown  4.0.0\n")
        with self.which("winget.exe"):
            self.assertEqual(
                detect.windows_apps(
                    {"git": "Git.Git", "zip": "7zip.7zip", "sub": "Sub.Text", "a": "A.B"}), [
                    ("git", "2.50.0", "update", "2.51.0", ""),
                    ("zip", "26.06", "ok", "26.06", ""),
                    ("sub", "yes", "unknown", "4.0.0", ""),
                    ("a", "", "new", "", "")])
        with self.which():
            self.assertEqual(detect.windows_apps({"git": "Git.Git"}), [])

    def test_homebrew_tools(self):
        def formula(name, latest, installed="", outdated=False):
            return {"name": name, "versions": {"stable": latest}, "outdated": outdated,
                    "installed": [{"version": installed}] if installed else []}

        tools = {"fd": "fd", "gh": "gh", "fzf": "fzf", "build-libraries": "xz zlib"}
        self.commands["brew --version"] = "Homebrew 7.0.21"
        self.commands["brew info --json=v2 --formula fd fzf gh xz zlib"] = json.dumps({
            "formulae": [formula("fd", "10.5.2", "10.4.0_1", True), formula("gh", "2.108.0"),
                         formula("fzf", "0.76.0"), formula("xz", "5.8.5", "5.8.5"),
                         formula("zlib", "1.4")]})
        with self.which("brew", "gh"):
            self.assertEqual(detect.formulae(tools), [
                ("homebrew", "7.0.21", "self", "", ""),
                ("fd", "10.4.0", "update", "10.5.2", ""),
                ("gh", "yes", "other", "", ""),
                ("fzf", "", "new", "0.76.0", ""),
                ("build-libraries", "", "new", "1 of 2 missing", "")])

    def test_homebrew_versions_come_from_its_website_until_it_is_installed(self):
        self.downloads[f"{detect.HOMEBREW}/formula/fd.json"] = {
            "name": "fd", "versions": {"stable": "10.5.2"}, "outdated": False, "installed": []}
        with self.which():
            self.assertEqual(detect.formulae({"fd": "fd"}), [
                ("homebrew", "", "new", "", ""), ("fd", "", "new", "10.5.2", "")])

    def test_mac_apps(self):
        def cask(name, latest, installed=None, updates=None, outdated=False, app=None):
            return {"token": name, "version": latest, "installed": installed,
                    "auto_updates": updates, "outdated": outdated,
                    "artifacts": [{"app": [app]}] if app else [{"zap": []}]}

        for app, version in (("Code.app", "1.151.1"), ("VLC.app", "3.0.20")):
            contents = self.directory / app / "Contents"
            contents.mkdir(parents=True)
            with open(contents / "Info.plist", "wb") as file:
                plistlib.dump({"CFBundleShortVersionString": version}, file)
        self.commands["brew info --json=v2 --cask code vlc spotify font"] = json.dumps({"casks": [
            cask("code", "1.152.0", "1.100.0", True, app="Code.app"),
            cask("vlc", "3.0.24", app="VLC.app"), cask("spotify", "1.3,5", app="Spotify.app"),
            cask("font", "3.5.1", "3.4.0", outdated=True)]})
        apps = {"vscode": "code", "vlc": "vlc", "spotify": "spotify", "font": "font"}
        with self.which("brew"), mock.patch.object(detect, "APPLICATIONS", self.directory):
            self.assertEqual(detect.casks(apps), [
                ("vscode", "1.151.1", "self", "1.152.0", ""),
                ("vlc", "3.0.20", "other", "3.0.24", ""),
                ("spotify", "", "new", "1.3", ""),
                ("font", "3.4.0", "update", "3.5.1", "")])

    def test_each_system_checks_its_own_packages(self):
        with mock.patch.dict(detect.os.environ, {"HOME": str(self.directory)}):
            apt, wsl = detect.checks("apt", False), detect.checks("apt", True)
            brew, none = detect.checks("brew", False), detect.checks("none", False)
        self.assertIn("build-libraries", apt)
        self.assertEqual(set(wsl) - set(apt), {"windows"})
        self.assertEqual(set(brew) - set(none), {"formulae", "casks"})
        self.assertEqual(set(none) - set(apt), set())
        self.assertNotIn("fzf", none)

    def test_extensions_ignore_prereleases_and_letter_case(self):
        self.commands["code --list-extensions --show-versions"] = "a.b@1.0.0"
        pre = [{"key": "Microsoft.VisualStudio.Code.PreRelease", "value": "true"}]
        self.downloads[detect.MARKETPLACE] = {"results": [{"extensions": [{
            "publisher": {"publisherName": "A"}, "extensionName": "B",
            "versions": [{"version": "2.1.0", "properties": pre}, {"version": "2.0.0"},
                         {"version": "2.0.0"}, {"version": "1.0.0"}]}]}]}
        with self.which("code"):
            self.assertEqual(detect.extensions(["A.b", "c.d"]), [
                ("A.b", "1.0.0", "update", "2.0.0", "2.0.0 1.0.0"), ("c.d", "", "new", "", "")])

    def test_offline_tools_are_still_listed(self):
        self.node_directory("24.2.0", "24.2.0")
        self.assertEqual(detect.node(self.directory), [("node", "24.2.0", "unknown", "", "")])

    def test_one_failing_check_does_not_stop_the_others(self):
        def broken():
            raise ValueError("unexpected answer")

        with mock.patch("sys.stderr") as errors:
            detect.write_check(self.directory, "broken", broken)
        self.assertEqual((self.directory / "broken.tsv").read_text(), "")
        self.assertIn("Could not check broken", str(errors.write.call_args_list))

    def test_unavailable_commands_give_no_output(self):
        with mock.patch.object(subprocess, "run", side_effect=FileNotFoundError):
            spec.loader.exec_module(fresh := importlib.util.module_from_spec(spec))
            self.assertEqual(fresh.run("missing"), "")


if __name__ == "__main__":
    unittest.main()
