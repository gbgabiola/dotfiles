#!/usr/bin/env python3
"""Find the installed and latest version of each tool; changes nothing.

menu.zsh runs this. It writes one tab-separated file per check to the output
directory, and the number of checks to "count" first. The columns are: id, installed versions (the default first), state, latest version and
the versions to choose from. The states are:

  new      not installed
  ok       up to date
  update   a newer version is available
  unknown  installed, but its version or the latest one could not be found
  self     installed, and updates itself
  other    installed another way, so it can't be changed here
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import urllib.request

GIT_TOOLS = {
    "fzf": "https://github.com/junegunn/fzf.git",
    "oh-my-zsh": "https://github.com/ohmyzsh/ohmyzsh.git",
    "powerlevel10k": "https://github.com/romkatv/powerlevel10k.git",
    "zsh-autosuggestions": "https://github.com/zsh-users/zsh-autosuggestions.git",
    "zsh-syntax-highlighting": "https://github.com/zsh-users/zsh-syntax-highlighting.git",
    "nvm": "https://github.com/nvm-sh/nvm.git",
    "pyenv": "https://github.com/pyenv/pyenv.git",
}
NODE_RELEASES = "https://nodejs.org/dist/index.json"
NODE_SCHEDULE = "https://raw.githubusercontent.com/nodejs/Release/main/schedule.json"
PYTHON_RELEASES = (
    "https://api.github.com/repos/pyenv/pyenv/contents/plugins/python-build/share/python-build"
)
PYTHON_SCHEDULE = "https://peps.python.org/api/release-cycle.json"
HOMEBREW = "https://formulae.brew.sh/api"
MARKETPLACE = "https://marketplace.visualstudio.com/_apis/public/gallery/extensionquery"
CHOICES = 8
TOOLS = Path(__file__).with_name("tools.tsv")
APPLICATIONS = Path("/Applications")
# Commands that show a tool is installed, even without its package.
COMMANDS = {"curl": "curl", "fzf": "fzf", "gh": "gh"}


def run(*command):
    """Return a command's output, or an empty string when it fails."""
    environment = {**os.environ, "LC_ALL": "C.UTF-8", "GIT_TERMINAL_PROMPT": "0"}
    try:
        result = subprocess.run(
            command, stdin=subprocess.DEVNULL, capture_output=True, text=True,
            errors="replace", env=environment, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def fetch(url, body=None, headers=None):
    """Return parsed JSON, or None when the request fails."""
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data, headers or {})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.load(response)
    except (OSError, ValueError):
        return None


def key(version):
    """Sort versions by their numbers."""
    return [int(part) for part in re.findall(r"\d+", version)]


def compare(installed, latest):
    if not installed:
        return "new"
    if not latest or installed == "yes":
        return "unknown"
    return "ok" if key(installed) >= key(latest) else "update"


def git_tool(tool, directory):
    """Check a tool installed as a Git checkout."""
    listing = run("git", "ls-remote", "--tags", "--refs", "--sort=-v:refname", GIT_TOOLS[tool])
    tags = re.findall(r"refs/tags/v?(\d+(?:\.\d+)+)$", listing, re.MULTILINE)[:CHOICES]
    latest = tags[0] if tags else ""
    if not directory.exists():
        return [(tool, "", "new", latest or "newest commit", " ".join(tags))]
    if not (directory / ".git").exists():
        return [(tool, "yes", "unknown", "", "")]

    def git(*arguments):
        return run("git", "-C", str(directory), *arguments)

    tag = git("describe", "--tags", "--exact-match").removeprefix("v")
    installed = tag if tag[:1].isdigit() else f"commit {git('rev-parse', '--short', 'HEAD')}"
    branch = git("symbolic-ref", "-q", "--short", "HEAD")
    if not branch:
        state = compare(installed, latest) if tag else "unknown"
        return [(tool, installed, state, latest, " ".join(tags))]
    # Compare commits on a branch, because its release tags can be older.
    remote = git("ls-remote", "origin", f"refs/heads/{branch}").split("\t")[0]
    if not remote:
        return [(tool, installed, "unknown", "", " ".join(tags))]
    behind = remote not in git("rev-list", "--max-count=1000", "HEAD").splitlines()
    return [(tool, installed, "update" if behind else "ok", "newest commit", " ".join(tags))]


def apt_policy(package):
    policy = run("apt-cache", "policy", package)
    found = dict(re.findall(r"^  (Installed|Candidate): (.+)$", policy, re.MULTILINE))
    return [
        "" if found.get(name, "(none)") == "(none)" else found[name]
        for name in ("Installed", "Candidate")
    ]


def short(version):
    """Drop the packaging parts of an apt version, as in 1:7.81.0-1ubuntu1."""
    return re.split(r"[-+~]|ubuntu", version.split(":", 1)[-1])[0]


def apt_tool(tool, package, command=""):
    installed, candidate = apt_policy(package)
    if installed:
        state = "ok" if installed == candidate else "update"
        return [(tool, short(installed), state, short(candidate), "")]
    if command and shutil.which(command):
        return [(tool, "yes", "unknown", "", "")]
    # Ubuntu's gh is far behind the repository the setup adds.
    return [(tool, "", "new", "" if tool == "gh" else short(candidate), "")]


def build_libraries(packages):
    missing = [
        package for package in packages
        if run("dpkg-query", "-W", "-f=${db:Status-Status}", package) != "installed"
    ]
    if missing:
        return [("build-libraries", "", "new", f"{len(missing)} of {len(packages)} missing", "")]
    return [("build-libraries", f"{len(packages)} packages", "ok", "", "")]


def homebrew_info(kind, names):
    """Describe Homebrew packages, from its website until it is installed."""
    group = "formulae" if kind == "formula" else "casks"
    if shutil.which("brew"):
        answer = run("brew", "info", "--json=v2", f"--{kind}", *names)
        found = json.loads(answer)[group] if answer else []
    else:
        with ThreadPoolExecutor(len(names)) as pool:
            found = pool.map(lambda name: fetch(f"{HOMEBREW}/{kind}/{name}.json"), names)
    key_name = "name" if kind == "formula" else "token"
    return {item[key_name]: item for item in found if item}


def formulae(tools):
    """Check Homebrew itself and the tools it installs as formulae."""
    version = re.search(r"\d+(\.\d+)+", run("brew", "--version"))
    rows = [("homebrew", version[0] if version else "", "self" if version else "new", "", "")]
    packages = {tool: names.split() for tool, names in tools.items()}
    info = homebrew_info("formula", sorted({name for names in packages.values() for name in names}))
    for tool, names in packages.items():
        found = [info.get(name, {}) for name in names]
        missing = sum(not item.get("installed") for item in found)
        if tool == "build-libraries":
            if missing:
                rows.append((tool, "", "new", f"{missing} of {len(names)} missing", ""))
            else:
                old = any(item["outdated"] for item in found)
                rows.append((tool, f"{len(names)} packages", "update" if old else "ok",
                             "newer versions" if old else "", ""))
            continue
        latest = found[0].get("versions", {}).get("stable") or ""
        if not missing:
            installed = found[0]["installed"][-1]["version"].partition("_")[0]
            rows.append((tool, installed, "update" if found[0]["outdated"] else "ok", latest, ""))
        elif shutil.which(COMMANDS.get(tool, tool)):
            rows.append((tool, "yes", "other", "", ""))
        else:
            rows.append((tool, "", "new", latest, ""))
    return rows


def app_version(cask):
    """Read an app's version from the app, as many apps update themselves."""
    for artifact in cask.get("artifacts", []):
        for name in artifact.get("app") or []:
            path = APPLICATIONS / str(name)
            if not path.is_dir():
                continue
            try:
                with open(path / "Contents/Info.plist", "rb") as file:
                    return plistlib.load(file).get("CFBundleShortVersionString") or "yes"
            except (OSError, ValueError):
                return "yes"
    return ""


def casks(apps):
    """Check the Mac apps and fonts that Homebrew installs as casks."""
    info = homebrew_info("cask", list(apps.values()))
    rows = []
    for tool, name in apps.items():
        cask = info.get(name, {})
        latest = cask.get("version", "").partition(",")[0]
        version, managed = app_version(cask), cask.get("installed")
        if managed:
            state = "self" if cask["auto_updates"] else "update" if cask["outdated"] else "ok"
            rows.append((tool, version or managed.partition(",")[0], state, latest, ""))
        else:
            rows.append((tool, version, "other" if version else "new", latest, ""))
    return rows


def newest_first(versions, default):
    versions = sorted(versions, key=key, reverse=True)
    if default in versions:
        versions.remove(default)
        versions.insert(0, default)
    return versions


def nvm_default(directory, installed):
    """Follow nvm's default alias to an installed version."""
    alias = "default"
    for _ in range(5):
        path = directory / "alias" / alias
        if not path.is_file():
            break
        alias = path.read_text().strip()
    newest = sorted(installed, key=key, reverse=True)
    if alias in ("node", "stable"):
        return newest[0] if newest else ""
    alias = alias.removeprefix("v")
    return next((v for v in newest if v == alias or v.startswith(f"{alias}.")), "")


def global_packages(directory):
    """List each Node.js version's global npm packages, except npm and links."""
    found = []
    for root in sorted(directory.glob("versions/node/v*/lib/node_modules")):
        packages = []
        for path in sorted([*root.glob("[!@.]*"), *root.glob("@*/*")]):
            name = path.relative_to(root).as_posix()
            if name in ("npm", "corepack") or path.is_symlink():
                continue
            try:
                version = json.loads((path / "package.json").read_text())["version"]
            except (OSError, ValueError, KeyError):
                continue
            packages.append(f"{name}@{version}")
        if packages:
            found.append(f"{root.parts[-3][1:]}|{' '.join(packages)}")
    return ";".join(found)


def node(directory):
    installed = [
        path.name[1:] for path in directory.glob("versions/node/v*")
        if (path / "bin/node").exists()
    ]
    installed = newest_first(installed, nvm_default(directory, installed))
    today = datetime.date.today().isoformat()
    schedule = fetch(NODE_SCHEDULE) or {}
    newest = {}
    latest = ""
    for release in fetch(NODE_RELEASES) or []:
        version = release["version"][1:]
        major = version.split(".")[0]
        if "-" in version or major in newest:
            continue
        note = "=LTS" if release["lts"] else ""
        if schedule.get(f"v{major}", {}).get("end", "9999") < today:
            note = "=EOL"
        elif release["lts"] and not latest:
            latest = version
        newest[major] = version + note
    state = "ok" if latest in installed and latest else compare(installed[0] if installed else "", latest)
    rows = [("node", " ".join(installed), state, latest, " ".join(list(newest.values())[:CHOICES]))]
    packages = global_packages(directory)
    return rows + ([("npm-globals", packages, "setup", "", "")] if packages else [])


def python(directory):
    versions = directory / "versions"
    installed = [
        path.name for path in versions.glob("3.*")
        if re.fullmatch(r"3\.\d+\.\d+", path.name) and not path.is_symlink()
    ]
    selected = directory / "version"
    default = selected.read_text().split()[:1] if selected.is_file() else []
    installed = newest_first(installed, default[0] if default else "")
    # An installed pyenv can only build the versions it already knows.
    definitions = directory / "plugins/python-build/share/python-build"
    if definitions.is_dir():
        names = [path.name for path in definitions.iterdir()]
    else:
        names = [entry["name"] for entry in fetch(PYTHON_RELEASES) or []]
    schedule = fetch(PYTHON_SCHEDULE) or {}
    newest = {}
    for name in sorted((n for n in names if re.fullmatch(r"3\.\d+\.\d+", n)), key=key, reverse=True):
        minor = name.rpartition(".")[0]
        ended = schedule.get(minor, {}).get("status") == "end-of-life"
        newest.setdefault(minor, name + ("=EOL" if ended else ""))
    choices = list(newest.values())[:CHOICES]
    latest = choices[0].partition("=")[0] if choices else ""
    state = "ok" if latest in installed and latest else compare(installed[0] if installed else "", latest)
    return [("python", " ".join(installed), state, latest, " ".join(choices))]


def windows_apps(apps):
    """Check the apps in a dictionary of tools and winget IDs."""
    if not shutil.which("winget.exe"):
        return []
    lines = run("winget.exe", "list", "--source", "winget").replace("\r", "\n").splitlines()
    if not any(" Id " in line for line in lines):
        print("winget could not list the installed Windows apps, so they are left out.", file=sys.stderr)
        return []
    rows = []
    for tool, app in apps.items():
        fields = next((line.split() for line in lines if app in line.split()), [])
        found = [f for f in fields[fields.index(app) + 1:] if f not in "<>"] if fields else []
        if not found:
            rows.append((tool, "", "new", "", ""))
        elif found[0] == "Unknown":
            rows.append((tool, "yes", "unknown", found[1] if len(found) > 1 else "", ""))
        else:
            rows.append((tool, found[0], "update" if len(found) > 1 else "ok", found[-1], ""))
    return rows


def stable_versions(extension):
    versions = [
        entry["version"] for entry in extension["versions"]
        if not any(
            item["key"].endswith("PreRelease") and item["value"] == "true"
            for item in entry.get("properties", []))
    ]
    return list(dict.fromkeys(versions))[:CHOICES]


def extensions(names):
    if not shutil.which("code"):
        return []
    installed = dict(
        line.strip().lower().rsplit("@", 1)
        for line in run("code", "--list-extensions", "--show-versions").splitlines() if "@" in line)
    # Flags 0x1 and 0x10 ask for the versions and their properties.
    query = {
        "filters": [{"criteria": [{"filterType": 7, "value": name} for name in names],
                     "pageSize": len(names)}],
        "flags": 0x11,
    }
    answer = fetch(MARKETPLACE, query, {
        "Content-Type": "application/json", "Accept": "application/json;api-version=7.2-preview.1"})
    versions = {
        f"{item['publisher']['publisherName']}.{item['extensionName']}".lower(): stable_versions(item)
        for item in (answer["results"][0]["extensions"] if answer else [])
    }
    rows = []
    for name in names:
        have, choices = installed.get(name.lower(), ""), versions.get(name.lower(), [])
        latest = choices[0] if choices else ""
        rows.append((name, have, compare(have, latest), latest, " ".join(choices)))
    return rows


def read_tools():
    """Read tools.tsv, where a dash means an empty field."""
    header, *lines = TOOLS.read_text().splitlines()
    return [
        dict(zip(header.split("\t"), ["" if f == "-" else f for f in line.split("\t")]))
        for line in lines
    ]


def package_checks(tools, manager, windows):
    """Check the tools that come from this system's package managers."""
    work = {}
    if manager == "apt":
        for tool in tools:
            if tool["id"] == "build-libraries":
                work[tool["id"]] = (build_libraries, tool["apt"].split())
            elif tool["apt"]:
                command = "fdfind" if tool["id"] == "fd" else COMMANDS.get(tool["id"], "")
                work[tool["id"]] = (apt_tool, tool["id"], tool["apt"], command)
    elif manager == "brew":
        names = {t["id"]: t["brew"] for t in tools if t["brew"] and t["id"] != "homebrew"}
        work["formulae"] = (formulae, {i: n for i, n in names.items() if ":" not in n})
        work["casks"] = (casks, {
            i: n.partition(":")[2] for i, n in names.items() if n.startswith("cask:")})
    if windows:
        work["windows"] = (windows_apps, {t["id"]: t["winget"] for t in tools if t["winget"]})
    return work


def checks(manager, windows):
    """Map each check's file name to a function and its arguments."""
    home = Path.home()
    zdotdir = Path(os.environ.get("ZDOTDIR") or home / ".config/zsh")
    oh_my_zsh = Path(os.environ.get("ZSH") or zdotdir / "oh-my-zsh")
    custom = Path(os.environ.get("ZSH_CUSTOM") or oh_my_zsh / "custom")
    nvm = Path(os.environ.get("NVM_DIR") or home / ".nvm")
    pyenv = Path(os.environ.get("PYENV_ROOT") or home / ".pyenv")
    fzf = home / ".fzf"
    tools = read_tools()
    from_git = {"fzf": (git_tool, "fzf", fzf)} if fzf.exists() else {}
    packages = [tool for tool in tools if tool["id"] not in from_git]
    return {
        **package_checks(packages, manager, windows),
        **from_git,
        "oh-my-zsh": (git_tool, "oh-my-zsh", oh_my_zsh),
        "powerlevel10k": (git_tool, "powerlevel10k", custom / "themes/powerlevel10k"),
        **{name: (git_tool, name, custom / "plugins" / name)
           for name in ("zsh-autosuggestions", "zsh-syntax-highlighting")},
        "nvm": (git_tool, "nvm", nvm),
        "node": (node, nvm),
        "pyenv": (git_tool, "pyenv", pyenv),
        "python": (python, pyenv),
        "extensions": (extensions, [t["id"] for t in tools if t["step"] == "Extensions"]),
    }


def write_check(directory, name, function, *arguments):
    try:
        rows = function(*arguments)
    except Exception as error:  # One broken check must not hide the other tools.
        print(f"Could not check {name}: {error}", file=sys.stderr)
        rows = []
    partial = directory / f"{name}.part"
    partial.write_text("".join("\t".join(row) + "\n" for row in rows))
    partial.rename(directory / f"{name}.tsv")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--packages", choices=("apt", "brew", "none"), default="none",
                        help="this system's package manager")
    parser.add_argument("--windows", action="store_true", help="also check Windows apps, on WSL")
    arguments = parser.parse_args()
    work = checks(arguments.packages, arguments.windows)
    (arguments.directory / "count").write_text(str(len(work)))
    with ThreadPoolExecutor(len(work)) as pool:
        for name, check in work.items():
            pool.submit(write_check, arguments.directory, name, *check)


if __name__ == "__main__":
    main()
