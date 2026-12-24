# Architecture

The repository holds configuration files and a small Python installer that
links them into place. Links point back into the checkout, so editing a file
here changes the live setting. Windows-side files are references to merge by
hand.

## Directory layout

| Path                    | Contents                                                                           |
| ----------------------- | ---------------------------------------------------------------------------------- |
| `home/`                 | Files linked into `~`: `.zshenv`, `.vimrc`, and the `.localrc.example` template    |
| `zsh/`                  | `.zshrc`, `.zshenv`, the Powerlevel10k prompt (`.p10k.zsh`), aliases and functions |
| `git/`                  | Shared Git settings and aliases (`config`) and global ignore patterns (`ignore`)   |
| `scripts/`              | Optional setup helpers and `update.zsh`                                            |
| `etc/wsl.conf`          | WSL settings to merge into `/etc/wsl.conf`                                         |
| `vscode/User/`          | VS Code settings and snippets to merge by hand                                     |
| `windows-terminal/`     | Windows Terminal settings to merge by hand                                         |
| `windows/winget.json`   | Windows apps to install with `winget import`                                       |
| `install.sh`, `sync.py` | The installer                                                                      |
| `setup.ps1`             | The setup menu for Windows itself                                                  |
| `restore.py`            | Restores a backup snapshot                                                         |
| `tests/`                | Python `unittest` suite                                                            |
| `backup/`               | Snapshots of replaced files, created by the installer and ignored by Git           |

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
- Moves are atomic no-replace renames (`renameat2` on Linux, `renamex_np` on
  macOS), and the snapshot and destination must share a filesystem. If another
  process creates or replaces a destination meanwhile, the backup is kept and
  restore reports an error.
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

`.zshrc` adds Homebrew's folder on Apple Silicon Macs. fzf's key bindings load
from its Git repository, Homebrew or apt, whichever is found first. `open` runs
Explorer on WSL and `xdg-open` on other Linux systems; macOS keeps its own.

Language tools are kept off the startup path: nvm's default version goes on
`PATH` without resolving aliases, pyenv's shims are added without a rehash, and
rbenv's shell integration loads the first time `rbenv` runs.

## System detection

`scripts/platform.zsh` tells the setup scripts which system they run on: macOS
or Linux, whether it is WSL, its name, and its package manager. Distributions
based on Debian or Ubuntu are recognized by `ID_LIKE` in `/etc/os-release`.
Any other distribution keeps its name and has no package manager here.

`scripts/tools.tsv` lists the optional tools once for every system: the menu
step, id, name, description, the tools it needs, and its `apt`, `brew` and
`winget` packages. A dash means there is none, and a tool that needs a package is
left out where it has none. Casks start with `cask:`, and `homebrew` marks
Homebrew itself. To add a tool from a package manager, add a line.

`bootstrap.zsh` shows the menu in `menu.zsh`, which gets the versions from
`detect.py` and changes nothing itself. Each choice then runs `tool.zsh`.

On Windows, `setup.ps1` reads the same list and does all of this in one file. It
works with the PowerShell 5.1 that comes with Windows, which reads UTF-8 files
correctly only with a byte order mark. Windows needs special rights for symbolic
links, so the Git settings are included by path instead.

## Git settings

Git reads `~/.config/git/config` and then `~/.gitconfig`, so this machine's
settings override the shared ones. The installer creates `~/.gitconfig` as a
regular file; without it, `git config --global` would write into the shared,
linked file. `~/.config/git/ignore` is Git's default global ignore file, so it
needs no `core.excludesFile`.

The shared settings keep history linear for squash-merge workflows: `git pull`
only fast-forwards, `git fetch` prunes branches deleted on the remote, and the
first `git push` of a new branch sets its upstream.
