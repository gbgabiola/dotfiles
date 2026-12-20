# Architecture

The repository holds configuration files and a small Python installer that
links them into place. Links point back into the checkout, so editing a file
here changes the live setting. Windows-side files are references to merge by
hand.

## Directory layout

| Path                    | Contents                                                                                                   |
| ----------------------- | ---------------------------------------------------------------------------------------------------------- |
| `home/`                 | Files linked into `~`: `.zshenv`, `.vimrc`, and the `.localrc.example` template                            |
| `zsh/`                  | `.zshrc`, `.zshenv`, the Powerlevel10k prompt (`.p10k.zsh`), aliases and functions                         |
| `git/`                  | Shared Git settings and aliases (`config`) and global ignore patterns (`ignore`)                           |
| `bin/`                  | Commands on `PATH`: `server [port]` serves the current directory on `127.0.0.1` (default 8000), and `nyan` |
| `scripts/`              | Optional setup helpers and `update.zsh`                                                                    |
| `etc/wsl.conf`          | WSL settings to merge into `/etc/wsl.conf`                                                                 |
| `vscode/User/`          | VS Code settings and snippets to merge by hand                                                             |
| `windows-terminal/`     | Windows Terminal settings to merge by hand                                                                 |
| `install.sh`, `sync.py` | The installer                                                                                              |
| `restore.py`            | Restores a backup snapshot                                                                                 |
| `tests/`                | Python `unittest` suite                                                                                    |
| `backup/`               | Snapshots of replaced files, created by the installer and ignored by Git                                   |

## Linking

`install.sh` refuses to run as root, checks for Python 3 and passes its
arguments to `sync.py`. With no arguments, `sync.py` links each entry of three
source directories:

| Source  | Destination     | Snapshot prefix |
| ------- | --------------- | --------------- |
| `home/` | `~`             | `sync-`         |
| `zsh/`  | `~/.config/zsh` | `sync-zsh-`     |
| `git/`  | `~/.config/git` | `sync-git-`     |

- It checks every destination before changing anything, and creates missing
  destination directories.
- It skips machine-specific files (`.localrc`, `.gitlocal`) and `*.example`
  templates.
- Links that already point to the same checkout are kept, so reruns are safe.
- When a destination entry exists, it asks before replacing it and moves the
  original into a new snapshot under `backup/`. Noninteractive runs skip
  conflicts. The snapshot and the destination must share a filesystem.
- `--dry-run` prints what it would do without writing.
- It warns when `ZDOTDIR` or `XDG_CONFIG_HOME` point somewhere the links won't
  be read.
- It never removes links, so renaming or deleting a file here leaves the old
  link behind.

## Restoring

`restore.py` moves the entries in one snapshot back to the destination its
prefix names, consuming them from the snapshot.

- It skips any destination that is neither missing nor still linked to this
  checkout.
- Moves are atomic no-replace renames, so restore needs Linux, and the
  snapshot and destination must share a filesystem. If another process creates
  or replaces a destination meanwhile, the backup is kept and restore reports
  an error.
- Before moving a managed link it prints a temporary recovery path. If rollback
  can't put that entry back, the entry stays at the printed path beside the
  snapshot. Inspect both paths before resolving the conflict and retrying, and
  after an interrupted run, check that path as well as the snapshot.

## Zsh startup

1. `~/.zshenv`, linked from `home/`, sets `ZDOTDIR=~/.config/zsh`. Systems that
   set `ZDOTDIR` in `/etc/zsh/zshenv` skip it.
2. Zsh reads `.zshenv` and `.zshrc` from `~/.config/zsh`.
3. `.zshrc` sets `PATH` and the editor, loads oh-my-zsh and the Powerlevel10k
   prompt, adds the installed language tools, loads fzf, the aliases and
   functions, and reads `~/.localrc` last.

Language tools are kept off the startup path: nvm's default version goes on
`PATH` without resolving aliases, pyenv's shims are added without a rehash, and
rbenv's shell integration loads the first time `rbenv` runs.

## Git settings

Git reads `~/.config/git/config` and then `~/.gitconfig`, so this machine's
settings override the shared ones. The installer creates `~/.gitconfig` as a
regular file; without it, `git config --global` would write into the shared,
linked file. `~/.config/git/ignore` is Git's default global ignore file, so it
needs no `core.excludesFile`.
