#!/usr/bin/env python3
"""Link the repository's home and Zsh files, saving any approved replacements."""

import argparse
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
LOCAL_FILES = {".localrc", ".gitlocal"}
SNAPSHOT_PREFIX = "sync-"


def default_targets():
    """Return (source, destination, snapshot prefix) for each managed directory."""
    home = Path.home()
    return [
        (ROOT / "home", home, SNAPSHOT_PREFIX),
        (ROOT / "zsh", home / ".config" / "zsh", SNAPSHOT_PREFIX + "zsh-"),
    ]


def target_for_snapshot(name):
    """Return the default source and destination that produced a snapshot."""
    matches = [
        target for target in default_targets() if name.startswith(target[2])
    ]
    source, destination, _ = max(matches, key=lambda target: len(target[2]),
                                 default=default_targets()[0])
    return source, destination


def managed_link(target, source):
    # Compare link paths without following the source entry itself.
    return target.is_symlink() and Path(
        os.path.abspath(target.parent / os.readlink(target))
    ) == source


def managed_entries(source):
    return [
        entry for entry in sorted(source.iterdir())
        if entry.name not in LOCAL_FILES and not entry.name.endswith(".example")
    ]


def check_target(parser, source, destination, backup, create):
    if not source.is_dir():
        parser.error(f"source must be an existing directory: {source}")
    if not destination.is_dir():
        # A missing default destination is created later, so its nearest
        # existing ancestor must already be a directory.
        existing = destination
        while not os.path.lexists(existing):
            existing = existing.parent
        if not create or existing == destination or not existing.is_dir():
            parser.error(f"destination must be an existing directory: {destination}")
    if source == destination or source in destination.parents:
        parser.error("destination must be outside the source directory")
    if source in backup.parents or backup == source:
        parser.error("source must be separate from the destination and backup")
    for entry in managed_entries(source):
        target = destination / entry.name
        if target in source.parents or backup == target or target in backup.parents:
            parser.error(f"destination entry overlaps the source or backup: {target}")


def link_entries(source, destination, backup, prefix, dry_run):
    if not destination.is_dir():
        if dry_run:
            print(f"Would create directory: {destination}")
        else:
            destination.mkdir(parents=True)
            print(f"Created directory: {destination}")

    snapshot = None
    for entry in managed_entries(source):
        target = destination / entry.name
        if managed_link(target, entry):
            continue
        conflict = target.is_symlink() or target.exists()
        if dry_run:
            action = "Would back up and replace" if conflict else "Would link"
            print(f"{action}: {target} -> {entry}")
            continue

        saved = None
        if conflict:
            if not sys.stdin.isatty() or input(
                f"Back up and replace {target}? [y/N] "
            ).strip().lower() not in {"y", "yes"}:
                print(f"Skipped: {target}", file=sys.stderr)
                continue
            if snapshot is None:
                backup.mkdir(parents=True, exist_ok=True)
                snapshot = Path(tempfile.mkdtemp(prefix=prefix, dir=backup))
                print(f"Backup snapshot: {snapshot}")
            saved = snapshot / target.name
            target.rename(saved)

        try:
            target.symlink_to(os.path.relpath(entry, destination))
        except OSError:
            if saved is not None and not os.path.lexists(target):
                saved.rename(target)
            raise
        print(f"Linked: {target} -> {entry}")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Without a source, home/ is linked into your home directory "
        "and zsh/ into ~/.config/zsh.",
    )
    parser.add_argument("source", nargs="?", type=Path)
    parser.add_argument("destination", nargs="?", type=Path)
    parser.add_argument("backup", nargs="?", type=Path, default=ROOT / "backup")
    parser.add_argument("--dry-run", action="store_true", help="preview without writing")
    args = parser.parse_args()
    backup = (ROOT / args.backup.expanduser()).resolve()

    if args.source is None:
        targets = [
            (source.resolve(), destination.expanduser().resolve(), prefix, True)
            for source, destination, prefix in default_targets()
        ]
        zdotdir = os.environ.get("ZDOTDIR")
        zsh_destination = targets[1][1]
        if zdotdir and Path(zdotdir).expanduser().resolve() != zsh_destination:
            print(
                f"Warning: ZDOTDIR is {zdotdir}, but Zsh files are linked into "
                f"{zsh_destination}.",
                file=sys.stderr,
            )
    else:
        source = (ROOT / args.source.expanduser()).resolve()
        destination = (args.destination or Path.home()).expanduser().resolve()
        prefix = next(
            (prefix for default_source, _, prefix in default_targets()
             if default_source.resolve() == source),
            SNAPSHOT_PREFIX,
        )
        targets = [(source, destination, prefix, False)]

    # Validate every target before changing anything.
    for source, destination, _, create in targets:
        check_target(parser, source, destination, backup, create)
    for source, destination, prefix, _ in targets:
        link_entries(source, destination, backup, prefix, args.dry_run)


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError) as exc:
        sys.exit(f"sync: {exc}")
