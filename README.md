# gbgabiola's dotfiles

[![README views](https://hits.sh/github.com/gbgabiola/dotfiles.svg?label=README%20views&color=006a60)](https://hits.sh/github.com/gbgabiola/dotfiles/)

Personal shell, Git, editor, and terminal settings for Ubuntu on WSL 2. Native
Ubuntu uses the same Linux setup. macOS and other Linux distributions are
untested.

## Install on Ubuntu or WSL

Run these commands in Ubuntu as your regular user. On WSL, keep the checkout
under your Linux home directory so the checkout and home directory share a
filesystem.

```sh
sudo apt update
sudo apt install git python3 zsh
git clone https://github.com/gbgabiola/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
bash install.sh --dry-run
bash install.sh
```

The installer links entries from `home/` into your home directory, from `zsh/`
into `~/.config/zsh` and from `git/` into `~/.config/git`, creating those
directories when needed. It skips local overrides and templates. If a
destination already exists, the installer asks before replacing it and saves
the original in a new `backup/sync-*` directory, or `backup/sync-zsh-*` and
`backup/sync-git-*` for Zsh and Git files. Noninteractive runs skip
conflicts. You can rerun the installer:
existing links to the same checkout are kept. Backing up a conflict requires
the backup location and the destination to share a filesystem.

To use Zsh as your login shell, run `chsh -s "$(command -v zsh)"` once and
start a new login session. Package installation and Windows app setup are
separate from linking dotfiles.

## Zsh

Zsh files live in `~/.config/zsh`. The linked `~/.zshenv` sets `ZDOTDIR` to
that directory; systems that already set `ZDOTDIR` in `/etc/zsh/zshenv` skip
it. The shared `zsh/.zshrc` uses oh-my-zsh with Powerlevel10k,
zsh-autosuggestions and zsh-syntax-highlighting, and loads nvm, pnpm, pyenv,
rbenv, autojump and fzf when they are installed. Without oh-my-zsh it falls
back to plain Zsh completion.

Run `zsh scripts/zsh.zsh` to install oh-my-zsh, Powerlevel10k and the plugins
into `~/.config/zsh/oh-my-zsh`. The theme and plugin releases are pinned in
that script, and existing installations are kept. Powerlevel10k needs a Nerd
Font. The `s`, `s.`, `s/` and related directory jumpers need fd and fzf
(`sudo apt install fd-find fzf`); fzf key bindings load from `~/.fzf.zsh` when
fzf is installed from its Git repository.

Aliases live in `zsh/aliases.zsh` and functions in `zsh/functions.zsh`. If you
previously kept aliases or functions in `$ZSH_CUSTOM`, remove those copies so
they don't load twice.

## Personalize this machine

If an older install linked `~/.localrc` to a tracked file, make it a regular
file **before** updating the checkout. From Ubuntu, run:

```sh
if [ -L "$HOME/.localrc" ] && [ -f "$HOME/.localrc" ]; then
  tmp=$(mktemp "$HOME/.localrc.XXXXXX") &&
    cp -- "$HOME/.localrc" "$tmp" &&
    mv -f -- "$tmp" "$HOME/.localrc"
fi
```

If the old link is already dangling, inspect it with `ls -l ~/.localrc`, remove
the link with `unlink ~/.localrc`, then use the template below.

- **Zsh overrides:** Copy `home/.localrc.example` to `~/.localrc` if you don't
  already have one. Add editor, locale, or machine-specific environment
  settings there. Zsh reads it at the end of `zsh/.zshrc`. Set `WINHOME` there
  to skip detecting the Windows profile used by `win` and `s/w`.
- **Git settings:** Shared settings, aliases and global ignore patterns are
  linked into `~/.config/git`. The installer creates `~/.gitconfig` as a
  regular file for this machine's identity, signing key and conditional
  includes. Git reads it after the shared file, and `git config --global`
  writes to it. Remove any old `GIT_AUTHOR_NAME` or `GIT_AUTHOR_EMAIL` exports
  from `~/.localrc` so they don't override the Git settings.

```sh
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

If your `~/.gitconfig` sets `core.excludesFile`, remove that setting to use the
shared ignore patterns. To sign commits, add `user.signingKey`,
`commit.gpgSign` and `tag.gpgSign` there as well.

## Optional development tools

Run `zsh scripts/nodejs.zsh` to install nvm and the current Node.js LTS.
The nvm release is pinned near the top of that script. New Zsh sessions put
nvm's default version on `PATH` without resolving aliases, which keeps startup
fast. Pin it with `nvm alias default <version>`; an alias such as `node` or
`lts/*` still works but loads more slowly.

For a project that needs a separate Python version, install the
[pyenv build dependencies](https://github.com/pyenv/pyenv/wiki#suggested-build-environment)
first. Then run `zsh scripts/python.zsh` for the latest Python 3.15 patch
known to your pyenv, or pass another version such as `3.14`. The script
pins pyenv for new installs and reuses an existing installation. It leaves
your global Python selection in place.

New Zsh sessions add pyenv's shims to `PATH`. Open a new shell and run the
`pyenv local` command printed by the installer from the project directory.
For `pyenv shell`, add `eval "$(pyenv init - zsh)"` to your own `~/.localrc`.

## Update and restore

From your checkout, run `zsh scripts/update.zsh`. It requires a clean
checkout with an upstream branch, pulls with `--ff-only`, and reruns the
installer. Update Ubuntu packages and language tooling separately.

To undo replacements made during a sync, use the snapshot path printed by
the installer:

```sh
python3 restore.py backup/sync-REPLACE-WITH-YOUR-SNAPSHOT
```

Snapshots named `sync-zsh-*` restore into `~/.config/zsh` and `sync-git-*` into
`~/.config/git`; others restore into your home directory. Restore moves the saved entries back, consuming those
entries from the snapshot. It skips any destination that is neither missing nor still linked to
this checkout. New links that replaced nothing have no backup; remove those
links individually if you no longer want them. Keep the checkout in place
while its links are in use.

Restore requires Linux with filesystem support for atomic no-replace renames.
Keep the snapshot and destination on the same filesystem. If another process
creates or replaces a destination during restore, the backup is kept and
restore reports an error. A temporary recovery path is printed before moving
a managed link. If automatic rollback cannot put that entry back, the entry
remains at the printed path beside the snapshot. Inspect both paths before
resolving the conflict and retrying. After an interrupted run, check the
printed recovery path as well as the snapshot.

## Configuration files

| File or directory | Where to apply changes |
| --- | --- |
| `home/` | Shared home files managed by the installer. Add personal shell overrides to `~/.localrc`. |
| `git/` | Shared Git settings and aliases (`config`) and global ignore patterns (`ignore`) the installer links into `~/.config/git`. Keep identity and signing in `~/.gitconfig`. |
| `zsh/` | Zsh files the installer links into `~/.config/zsh`: `.zshrc`, `.zshenv`, the Powerlevel10k prompt (`.p10k.zsh`, regenerate with `p10k configure`), aliases and functions. |
| `windows-terminal/settings.json` | Merge into Windows Terminal's settings JSON. The default profile is `Ubuntu-WSL`, with optional `ddev` and Git Bash profiles. Adapt profile GUIDs to your installed profiles. |
| `vscode/User/settings.json` | Merge into VS Code User Settings (JSON), or Remote Settings (JSON) for WSL-specific settings. Review the Windows Terminal executable path and installed shell profiles. |
| `etc/wsl.conf` | Merge into `/etc/wsl.conf` inside Ubuntu with `sudo`, then run `wsl.exe --shutdown` from Windows. It turns on systemd and keeps Windows drives at `/mnt/c`, which the shell functions expect. WSL's default memory and swap limits need no `.wslconfig`. |
| `bin/` and `scripts/` | User commands and optional setup utilities. `server [port]` serves the current directory on `127.0.0.1`, using port 8000 by default. |

Install FiraCode NFM and Hack Nerd Font Mono, or select fonts already installed
on your machine. The VS Code reference uses Dracula and Material Icon Theme;
install them if you want to use those settings:

```sh
code --install-extension dracula-theme.theme-dracula
code --install-extension PKief.material-icon-theme
```

Run `zsh scripts/vscode.zsh` to choose additional extensions. The supplied
VS Code settings use manual application updates and disable automatic extension
checks and updates. Review updates manually in VS Code.

When removing or renaming a file under `home/`, `zsh/` or `git/`, inspect the
corresponding link. Sync does not prune old links. Earlier versions linked
`~/.zshrc` from `home/`; Zsh now reads `~/.config/zsh/.zshrc`, so unlink an old
`~/.zshrc` that points into this checkout. Earlier versions also linked
`~/.gitconfig` and `~/.gitignore`; the installer replaces the old
`~/.gitconfig` link with a regular file that still includes `~/.gitlocal`, and
an old `~/.gitignore` link can be unlinked. After updating from a
version that included the retired terminal configuration, inspect old links
before removing them, and only unlink entries that point into this checkout.

## Validation

With Python 3, Git, Vim, Bash, and Zsh installed, run from the checkout:

```sh
python3 -B -m unittest discover -s tests -v
```

Tests use temporary directories and stub privileged commands. They also check
that the VS Code and Windows Terminal references parse without duplicate keys,
so run them after editing those files. Run as a regular user so the installer
integration tests execute. GitHub Actions runs the suite and shell syntax checks
for pull requests and pushes to main.

## Versioning

Releases follow [Semantic Versioning](https://semver.org) and are tagged
`vX.Y.Z`. Changes reach `main` only through pull requests that pass the
`validate` and `title` checks; a ruleset blocks direct and force pushes. Pull
requests are squash-merged, so each title becomes one commit on `main` and must
follow [Conventional Commits](https://www.conventionalcommits.org),
for example `fix(zsh): skip insecure completion directories`. A check rejects
other titles.

After each merge, [release-please](https://github.com/googleapis/release-please)
updates a release pull request with the next version and `CHANGELOG.md` entries:
`fix` and `perf` bump the patch version, `feat` the minor version, and a `!`
after the type or a `BREAKING CHANGE:` footer the major version. Other types
don't start a release on their own and are left out of the changelog. Merge the
release pull request to tag the release and publish it on GitHub.

The release workflow opens that pull request as a GitHub App, so its checks run
like any other. It needs the App installed on the repository with read and
write access to contents, issues and pull requests, and its client ID and a
private key stored as the `RELEASE_APP_CLIENT_ID` and `RELEASE_APP_PRIVATE_KEY`
repository secrets.

## Credits

- [@holman](https://github.com/holman)
- [@jldeen](https://github.com/jldeen)
- [@denysdovhan](https://github.com/denysdovhan)
- [@sapegin](https://github.com/sapegin)

## License

Copyright © 2019–2026 [gbgabiola](https://gbgabiola.vercel.app).

This repository is licensed under the [MIT License](LICENSE).
