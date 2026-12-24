# Setup

Run every command as your regular user, not with `sudo`. On WSL, run them in
Ubuntu and keep the checkout under your Linux home directory, so the checkout
and home directory share a filesystem.

## Install

First install Git, Python 3 and Zsh. On Ubuntu and Debian:

```sh
sudo apt update
sudo apt install git python3 zsh
```

On macOS, which has Zsh:

```sh
xcode-select --install
```

Then link the dotfiles:

```sh
git clone https://github.com/gbgabiola/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
bash install.sh --dry-run
bash install.sh
```

The installer links `home/` into your home directory, `zsh/` into
`~/.config/zsh` and `git/` into `~/.config/git`. When a destination already
exists, it asks before replacing it and keeps the original in a backup
snapshot. You can rerun it at any time. See
[Architecture](architecture.md#linking) for details.

To use Zsh as your login shell, run `chsh -s "$(command -v zsh)"` once and start
a new login session.

## Zsh

`zsh/.zshrc` uses oh-my-zsh with Powerlevel10k, zsh-autosuggestions and
zsh-syntax-highlighting, and loads nvm, pnpm, pyenv, rbenv, autojump and fzf
when they are installed. Without oh-my-zsh it falls back to plain Zsh
completion.

Run `zsh scripts/zsh.zsh` to choose which of oh-my-zsh, Powerlevel10k and the
plugins to install into `~/.config/zsh/oh-my-zsh`, or to update them. New
installs use the theme and plugin releases pinned in that script.

- Powerlevel10k needs a Nerd Font. Regenerate `zsh/.p10k.zsh` with
  `p10k configure`.
- The `s`, `s.`, `s/` and related directory jumpers need fd and fzf
  (`sudo apt install fd-find fzf`, or `brew install fd fzf` on macOS). fzf's
  key bindings load however it was installed.
- Aliases live in `zsh/aliases.zsh` and functions in `zsh/functions.zsh`. If
  you kept copies in `$ZSH_CUSTOM`, remove them so they don't load twice.

### Shortcuts

| Command                                | Does                                                               |
| -------------------------------------- | ------------------------------------------------------------------ |
| `dev`, `hub`, `sandbox`                | Go to `~/dev`, `~/dev/github` or `~/dev/sandbox`                   |
| `win`                                  | Go to your Windows user profile, on WSL                            |
| `...`, `....`                          | Go up two or three directories                                     |
| `s`, `s.`                              | Pick a directory below this one with fzf; `s.` includes hidden     |
| `s/`, `s/x`                            | Pick any directory outside `/mnt/c`; `s/x` matches exactly         |
| `s/w`, `s.p`, `s.m`                    | Pick a directory in the Windows profile, `~/pictures` or `~/music` |
| `cpm <dir>`, `mvm <dir>`               | Pick files with fzf and copy or move them to `<dir>`               |
| `vs <file>...`                         | Open each file in VS Code                                          |
| `open <path>`                          | Open a file or folder with the desktop, or with Windows on WSL     |
| `cpwd`                                 | Copy the current path to the clipboard                             |
| `dlf <path>`                           | Delete a file or directory permanently, after confirming           |
| `l`, `ll`, `l.`, `ll.`                 | List files; `ll` shows details and `.` includes hidden files       |
| `zconfig`, `zalias`, `zdir`, `zcustom` | Edit `.zshrc` or the aliases, or go to the Zsh or custom folder    |
| `dotup`                                | Update the dotfiles from any directory                             |

The Git aliases are in `git/config`. `git s` shows a short status, `git l` a
graph of every branch, and `git main` switches to the default branch and pulls
it, for example after a pull request is merged.

## Personalize this machine

### Zsh overrides

Copy `home/.localrc.example` to `~/.localrc` if you don't already have one, and
add editor, locale or machine-specific environment settings there. Zsh reads it
last. Set `WINHOME` there to skip detecting the Windows profile used by `win`
and `s/w`.

### Git identity and signing

The installer creates `~/.gitconfig` as a regular file for this machine. Git
reads it after the shared settings, and `git config --global` writes to it:

```sh
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

`zsh scripts/ssh.zsh` asks for these as well, together with SSH keys.

- To sign commits, add `user.signingKey`, `commit.gpgSign` and `tag.gpgSign`
  there as well.
- If it sets `core.excludesFile`, remove that setting to use the shared ignore
  patterns.
- Remove any `GIT_AUTHOR_NAME` or `GIT_AUTHOR_EMAIL` exports from `~/.localrc`
  so they don't override Git's settings.

### SSH keys and organizations

Run `zsh scripts/ssh.zsh` to set up your personal Git identity and SSH key, then
as many organizations as you need. For each organization it asks for:

- a folder, such as `~/dev/work/acme`. Repositories inside it commit with that
  organization's email.
- an SSH key of its own, if it needs a separate account. Answer no when your
  personal account already has access.
- whether to sign its commits with that key.

It only writes to your home directory, so no names, emails or keys end up in
this repository:

| File                                    | Holds                                                     |
| --------------------------------------- | --------------------------------------------------------- |
| `~/.ssh/id_ed25519`, `~/.ssh/id_<name>` | The personal and organization keys                        |
| `~/.ssh/config.d/<host>-<name>.conf`    | The host alias that selects each key                      |
| `~/.ssh/config`                         | One added `Include` line; the original is `config.backup` |
| `<folder>/.gitconfig-<name>`            | The organization's email and signing key                  |
| `~/.gitconfig`                          | Your default identity, and which folder uses which file   |

Clone with the normal URL, such as `git@github.com:Acme/app.git`: Git switches
to the right key from the organization name in it. Clone into the organization's
folder so commits get the right email too. Check a repository with
`git config user.email` and `git ls-remote --get-url`.

- Add each public key the script prints to the matching account. GitHub needs it
  added a second time as a signing key to mark commits as verified.
- Rerun the script to add an organization later. It keeps keys, hosts and
  identities that already exist, and can use an existing key file.
- Azure DevOps only accepts RSA keys, so the script creates one for it. Use
  `ssh.dev.azure.com` as the host.
- With a passphrase, run `eval "$(ssh-agent -s)"` to type it once per session.
- If a network blocks SSH, set `HostName ssh.github.com` and `Port 443` in the
  GitHub files under `~/.ssh/config.d/`.

## Optional development tools

Run `zsh scripts/bootstrap.zsh` for a menu of every tool below. It checks which
versions you have and which are available, then shows the tools step by step.
Nothing is selected at first, and nothing changes until you start it from the
Review step. Rerun it whenever you want to check for updates.

| Key            | Does                                                                  |
| -------------- | --------------------------------------------------------------------- |
| `↑` `↓`        | Move                                                                  |
| `Space`        | Install the tool, or update it to the latest version                  |
| `o`            | More options: choose a version, uninstall, or carry npm packages over |
| `a`            | Select everything in the step that is missing or outdated             |
| `Enter` or `→` | Next step; on Review, start                                           |
| `←`            | Previous step                                                         |
| `y`            | Start from Review when something will be uninstalled                  |
| `q`            | Quit without changing anything                                        |

- **Order:** a tool that needs another one stays locked until you select it, such
  as Node.js and nvm. If one fails, those that need it are skipped, the rest
  still run, and the failed ones are listed at the end.
- **Systems:** the menu offers what fits your system. Ubuntu and Debian use
  `apt`, macOS uses Homebrew, and WSL adds a step for the Windows apps. On other
  Linux distributions, the tools that need a package manager are left out; build
  Python only after installing [its build
  packages](https://github.com/pyenv/pyenv/wiki#suggested-build-environment).
- **Versions:** pick one from the list or type it. `apt` and Homebrew packages
  and oh-my-zsh only offer the latest. A tool cloned from a branch follows that
  branch until you choose a release for it.
- **Uninstalling:** removing nvm, pyenv or oh-my-zsh also removes what is
  installed inside it. A folder with local changes is left alone, and your own
  files in oh-my-zsh's `custom/` move to `oh-my-zsh-custom-<date>` next to it.
  Homebrew, curl, the compilers, the build libraries, Windows Terminal and
  iTerm2 can't be uninstalled here.

The menu needs a terminal and Python 3. Without them, `bootstrap.zsh` runs the
scripts below one after the other, without the Homebrew packages on macOS. They
ask simple yes/no questions and also work on their own. New installs use the
versions pinned in each script:

| Command                   | Asks about                                                                |
| ------------------------- | ------------------------------------------------------------------------- |
| `zsh scripts/apt.zsh`     | build-essential, curl, fd, fzf, the Python build libraries and GitHub CLI |
| `zsh scripts/zsh.zsh`     | oh-my-zsh, Powerlevel10k, zsh-autosuggestions and zsh-syntax-highlighting |
| `zsh scripts/nodejs.zsh`  | nvm and the current Node.js LTS                                           |
| `zsh scripts/python.zsh`  | pyenv and a Python version for projects that need one                     |
| `zsh scripts/windows.zsh` | Each app in `windows/winget.json`, on WSL only                            |
| `zsh scripts/vscode.zsh`  | Each VS Code extension, on WSL for the Linux side                         |
| `zsh scripts/ssh.zsh`     | Git identities and SSH keys, personal and per organization                |

### macOS

The menu offers Homebrew first, because the command-line tools and apps need it.
Its installer explains what it does and asks for your password. The apps are
iTerm2, VS Code, Sublime Text, Chrome, Postman, Spotify and VLC, plus the FiraCode
and Hack Nerd Fonts for the Zsh prompt. Most apps update themselves, so the menu
only installs and uninstalls those. Apps that Homebrew didn't install are shown
but left alone.

### Command-line tools

`scripts/apt.zsh` asks first, then installs your choices together with `sudo
apt-get`. It finds updates in apt's package lists, so let it refresh them if you
haven't run `apt update` lately. fzf cloned to `~/.fzf` updates there. nvm
downloads with curl, and npm packages with native code build with the compilers
in build-essential. GitHub CLI comes from [its own apt
repository](https://github.com/cli/cli/blob/trunk/docs/install_linux.md#debian),
which the script adds, because Ubuntu's `gh` package is far behind. Install
database servers per project when one needs them.

### Node.js

`scripts/nodejs.zsh` pins the nvm release for new installs near its top. A newer
Node.js LTS installs next to the versions you have, and the script asks before
making it the default. In the menu, updating Node.js makes the new version the
default, while choosing versions keeps the one you have.

Packages installed with `npm install -g` stay with the old version. After you
select a new version in the menu, select **Global npm packages** below it to copy
them over, or press `o` to pick the version and packages to copy. Outside the
menu, use `nvm reinstall-packages <old version>`.

New Zsh sessions put nvm's default version on `PATH` without resolving aliases,
which keeps startup fast. Pin it with `nvm alias default <version>`; an alias
such as `node` or `lts/*` still works but loads more slowly.

### Python

Install the Python build libraries from the menu, or with `zsh scripts/apt.zsh`, first.
`zsh scripts/python.zsh` updates pyenv, then offers Python 3.15 and the latest
patch for each Python 3 version you have; pass a version such as `3.14` to check
only that one. New patches install next to the old ones and your global Python
selection stays in place, so switch with `pyenv global` or `pyenv local`.

New Zsh sessions add pyenv's shims to `PATH`. Open a new shell and run the
`pyenv local` command the script prints from the project directory. For
`pyenv shell`, add `eval "$(pyenv init - zsh)"` to `~/.localrc`.

## Windows

### Setup menu

`setup.ps1` sets up Windows itself, with or without WSL. Clone the repository to a
Windows folder and run it in PowerShell; see the [README](../README.md#windows)
for the commands. It uses the same keys as the menu above, asks winget which apps
you have, and changes nothing until you start it from the Review step.

- **Apps** installs, updates, switches or uninstalls the apps below. Windows asks
  for permission when an app needs it. Some apps, such as VLC, open their own
  uninstall window; the script says when you still have to finish there.
- **Git** adds the shared `git/config` and `git/ignore` to the top of
  `~/.gitconfig`, so the settings you already have keep priority. The previous
  file is saved as `.gitconfig.backup`. Keep the clone in place while you use
  them; the menu can remove them again. Set your name and email with `git config
  --global`.
- **WSL** installs Ubuntu and prints what to run inside it. If Windows refuses,
  the script shows the command for an administrator window. The menu never
  removes a Linux distribution, because that deletes its files.

### Apps

`windows/winget.json` lists the Windows apps: WSL, Ubuntu, Windows Terminal,
Git, VS Code, Sublime Text, Chrome, Postman, 7-Zip, IrfanView, Spotify and VLC.
From the checkout in Ubuntu, run `zsh scripts/windows.zsh` to choose which
to install or update, or install all the missing ones with winget:

```sh
winget.exe import --import-file "$(wslpath -w windows/winget.json)" --no-upgrade
```

In PowerShell, the same command starts with `winget import`. `--no-upgrade` leaves installed apps at their current versions. To refresh the
list from a machine, run `winget export` in PowerShell and keep the apps you
want.

### Settings

These files are references to merge by hand; the installer doesn't apply them.

| File                             | How to apply it                                                                                                                                                                               |
| -------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `etc/wsl.conf`                   | Merge into `/etc/wsl.conf` inside Ubuntu with `sudo`, then run `wsl.exe --shutdown` from Windows. It turns on systemd and keeps Windows drives at `/mnt/c`, which the shell functions expect. |
| `windows-terminal/settings.json` | Merge into Windows Terminal's settings JSON. The default profile is `Ubuntu-WSL`, with optional `ddev` and Git Bash profiles. Adapt the profile GUIDs to your installed profiles.             |
| `vscode/User/settings.json`      | Merge into VS Code User Settings (JSON), or Remote Settings (JSON) for WSL-specific settings. Review the Windows Terminal executable path and installed shell profiles.                       |
| `vscode/User/snippets/`          | Copy into `%APPDATA%\Code\User\snippets`. `html.json` adds `htmlbase`, a page template that links `../base.css`.                                                                              |

WSL's default memory and swap limits need no `.wslconfig`.

Install FiraCode NFM and Hack Nerd Font Mono, or select fonts already
installed on your machine.

### VS Code

Settings Sync, signed in with GitHub, restores the settings, snippets and
Windows-side extensions. The files in `vscode/User/` match what it holds, as a
reference for reviewing changes and for machines without Settings Sync.

Settings Sync doesn't install extensions inside WSL, where the extensions that
work on files must run. From Ubuntu, run `zsh scripts/vscode.zsh` to install
ESLint, Prettier, GitLens, npm and path IntelliSense, TypeScript Nightly,
Markdown All in One, Live Server, Code Runner and WakaTime into VS Code's WSL
server. It asks before installing each missing one, then once about updating the
extensions you already have, because VS Code can't list pending updates.

Without Settings Sync, install the Windows-side extensions from PowerShell:

```powershell
code --install-extension dracula-theme.theme-dracula
code --install-extension PKief.material-icon-theme
code --install-extension ms-vscode-remote.remote-wsl
code --install-extension ms-vscode-remote.remote-ssh
code --install-extension formulahendry.auto-close-tag
code --install-extension formulahendry.auto-rename-tag
code --install-extension xabikos.JavaScriptSnippets
code --install-extension dsznajder.es7-react-js-snippets
```

The VS Code settings turn off automatic application and extension updates, so
review updates in VS Code yourself.

## Update

Run `dotup` from any directory, or `zsh scripts/update.zsh` from the checkout.
It requires a clean checkout with an upstream branch, pulls with `--ff-only` and
reruns the installer. To update the optional tools, run `zsh
scripts/bootstrap.zsh`.

## Restore

To undo the replacements a sync made, pass the snapshot path the installer
printed:

```sh
python3 restore.py backup/sync-REPLACE-WITH-YOUR-SNAPSHOT
```

Links that replaced nothing have no backup; unlink those individually if you no
longer want them. Keep the checkout in place while its links are in use. See
[Architecture](architecture.md#restoring) for how restore handles conflicts.

## Upgrading from older versions

The installer doesn't remove old links. Before unlinking anything, check with
`ls -l` that it points into this checkout.

- **`~/.localrc` linked to a tracked file:** make it a regular file
  **before** updating the checkout:

  ```sh
  if [ -L "$HOME/.localrc" ] && [ -f "$HOME/.localrc" ]; then
    tmp=$(mktemp "$HOME/.localrc.XXXXXX") &&
      cp -- "$HOME/.localrc" "$tmp" &&
      mv -f -- "$tmp" "$HOME/.localrc"
  fi
  ```

  If the link is already dangling, remove it with `unlink ~/.localrc` and copy
  the template as described above.

- **`~/.zshrc`:** Zsh now reads `~/.config/zsh/.zshrc`, so unlink an old
  `~/.zshrc` that points into the checkout.
- **`~/.gitconfig` and `~/.gitignore`:** the installer replaces the old
  `~/.gitconfig` link with a regular file that still includes `~/.gitlocal`.
  Unlink an old `~/.gitignore`.
- **Retired terminal configuration:** unlink entries that point into the
  checkout.
