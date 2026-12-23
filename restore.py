#!/usr/bin/env python3
"""Restore entries from one sync snapshot into an existing home directory."""

import argparse
import ctypes
import errno
import os
from pathlib import Path
import sys
import tempfile

from sync import managed_link, target_for_snapshot


def move_without_overwrite(source, destination):
    """Atomically move an entry only when its destination is absent."""
    libc = ctypes.CDLL(None, use_errno=True)
    paths = os.fsencode(source), os.fsencode(destination)
    if hasattr(libc, "renameat2"):  # Linux
        at_fdcwd = -100
        rename_noreplace = 1
        rename = libc.renameat2
        rename.argtypes = [
            ctypes.c_int, ctypes.c_char_p,
            ctypes.c_int, ctypes.c_char_p, ctypes.c_uint,
        ]
        arguments = at_fdcwd, paths[0], at_fdcwd, paths[1], rename_noreplace
    elif hasattr(libc, "renamex_np"):  # macOS
        rename_excl = 4
        rename = libc.renamex_np
        rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        arguments = *paths, rename_excl
    else:
        raise OSError(
            errno.ENOTSUP, "Safe restore requires Linux renameat2 or macOS renamex_np"
        )
    rename.restype = ctypes.c_int
    if rename(*arguments) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(destination))


def restore_entry(saved, target, source):
    if not os.path.lexists(target):
        move_without_overwrite(saved, target)
        return True
    if not managed_link(target, source):
        print(f"Skipped unrelated entry: {target}", file=sys.stderr)
        return False

    # Preserve the actual entry before checking it again. A concurrent writer
    # may have replaced the managed link since the initial check.
    recovery = Path(tempfile.mkdtemp(prefix="restore-", dir=saved.parent.parent))
    held = recovery / target.name
    print(f"Recovery staging path: {held}", flush=True)
    try:
        move_without_overwrite(target, held)
        if not held.is_symlink() or Path(
            os.path.abspath(target.parent / os.readlink(held))
        ) != source:
            raise FileExistsError(
                errno.EEXIST, "Destination changed during restore", str(target)
            )
        move_without_overwrite(saved, target)
        held.unlink()
    except OSError:
        if os.path.lexists(held):
            try:
                move_without_overwrite(held, target)
            except OSError:
                print(f"Previous destination preserved at: {held}", file=sys.stderr)
        raise
    finally:
        # A nonempty recovery directory contains data needed for recovery.
        try:
            recovery.rmdir()
        except OSError:
            pass
    return True


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="By default, sync-zsh-* snapshots restore into ~/.config/zsh, "
        "sync-git-* snapshots into ~/.config/git and other snapshots into your "
        "home directory.",
    )
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    snapshot = args.snapshot.expanduser().resolve()
    default_source, default_destination = target_for_snapshot(snapshot.name)
    destination = (args.destination or default_destination).expanduser().resolve()
    source = (args.source or default_source).expanduser().resolve()
    if not snapshot.is_dir() or not destination.is_dir():
        parser.error("snapshot and destination must be existing directories")
    if (snapshot in destination.parents or snapshot in source.parents
            or source in snapshot.parents or snapshot == destination
            or snapshot == source or destination == source):
        parser.error("snapshot, source, and destination must be separate")

    for saved in sorted(snapshot.iterdir()):
        target = destination / saved.name
        if target in snapshot.parents or target in source.parents:
            parser.error(f"destination entry overlaps the snapshot or source: {target}")

    for saved in sorted(snapshot.iterdir()):
        target = destination / saved.name
        if restore_entry(saved, target, source / saved.name):
            print(f"Restored: {target}")


if __name__ == "__main__":
    try:
        main()
    except OSError as exc:
        sys.exit(f"restore: {exc}")
