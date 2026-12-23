#!/usr/bin/env python3
"""Find the installed and latest version of each tool; changes nothing.

menu.zsh runs this. It writes one tab-separated file per check to the output
directory: id, installed versions (the default first), state, latest version and
the versions to choose from. The states are:

  new      not installed
  ok       up to date
  update   a newer version is available
  unknown  installed, but its version or the latest one could not be found
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime
import json
import os
from pathlib import Path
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
MARKETPLACE = "https://marketplace.visualstudio.com/_apis/public/gallery/extensionquery"
CHOICES = 8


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
    if not shutil.which("winget.exe"):
        return []
    lines = run("winget.exe", "list", "--source", "winget").replace("\r", "\n").splitlines()
    if not any(" Id " in line for line in lines):
        print("winget could not list the installed Windows apps, so they are left out.", file=sys.stderr)
        return []
    rows = []
    for app in apps:
        fields = next((line.split() for line in lines if app in line.split()), [])
        found = [f for f in fields[fields.index(app) + 1:] if f not in "<>"] if fields else []
        if not found:
            rows.append((app, "", "new", "", ""))
        elif found[0] == "Unknown":
            rows.append((app, "yes", "unknown", found[1] if len(found) > 1 else "", ""))
        else:
            rows.append((app, found[0], "update" if len(found) > 1 else "ok", found[-1], ""))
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


def checks(arguments):
    """Map each check's file name to a function and its arguments."""
    home = Path.home()
    zdotdir = Path(os.environ.get("ZDOTDIR") or home / ".config/zsh")
    oh_my_zsh = Path(os.environ.get("ZSH") or zdotdir / "oh-my-zsh")
    custom = Path(os.environ.get("ZSH_CUSTOM") or oh_my_zsh / "custom")
    nvm = Path(os.environ.get("NVM_DIR") or home / ".nvm")
    pyenv = Path(os.environ.get("PYENV_ROOT") or home / ".pyenv")
    fzf = home / ".fzf"
    return {
        "build-essential": (apt_tool, "build-essential", "build-essential"),
        "curl": (apt_tool, "curl", "curl", "curl"),
        "fd": (apt_tool, "fd", "fd-find", "fdfind"),
        "fzf": (git_tool, "fzf", fzf) if fzf.exists() else (apt_tool, "fzf", "fzf", "fzf"),
        "gh": (apt_tool, "gh", "gh", "gh"),
        "build-libraries": (build_libraries, arguments.libraries.split()),
        "oh-my-zsh": (git_tool, "oh-my-zsh", oh_my_zsh),
        "powerlevel10k": (git_tool, "powerlevel10k", custom / "themes/powerlevel10k"),
        **{name: (git_tool, name, custom / "plugins" / name)
           for name in ("zsh-autosuggestions", "zsh-syntax-highlighting")},
        "nvm": (git_tool, "nvm", nvm),
        "node": (node, nvm),
        "pyenv": (git_tool, "pyenv", pyenv),
        "python": (python, pyenv),
        "windows": (windows_apps, arguments.apps.split()),
        "extensions": (extensions, arguments.extensions.split()),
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
    parser.add_argument("--libraries", default="", help="apt packages pyenv builds need")
    parser.add_argument("--apps", default="", help="winget package IDs")
    parser.add_argument("--extensions", default="", help="VS Code extension IDs")
    arguments = parser.parse_args()
    work = checks(arguments)
    with ThreadPoolExecutor(len(work)) as pool:
        for name, check in work.items():
            pool.submit(write_check, arguments.directory, name, *check)


if __name__ == "__main__":
    main()
