# gbgabiola's dotfiles

[![Dotfiles validation](https://github.com/gbgabiola/dotfiles/actions/workflows/ci.yml/badge.svg)](https://github.com/gbgabiola/dotfiles/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/gbgabiola/dotfiles?color=006a60)](https://github.com/gbgabiola/dotfiles/releases/latest)
[![README views](https://hits.sh/github.com/gbgabiola/dotfiles.svg?label=README%20views&color=006a60)](https://hits.sh/github.com/gbgabiola/dotfiles/)

Personal shell, Git, editor, and terminal settings for Ubuntu on WSL 2, which
also work on macOS and Debian-based Linux.

A small Python installer links the Zsh (oh-my-zsh and Powerlevel10k), Git and
Vim settings into place. The VS Code, Windows Terminal and WSL settings are
references to merge by hand.

## Supported systems

| System                     | Shell, Git and Vim settings | Optional tools menu                           |
| -------------------------- | --------------------------- | --------------------------------------------- |
| Ubuntu on WSL 2            | Yes                         | Everything, with Windows apps                 |
| Ubuntu, Debian and similar | Yes                         | Everything but desktop apps                   |
| macOS                      | Yes                         | Everything, with Mac apps, through Homebrew   |
| Other Linux distributions  | Untested                    | Zsh, Node.js, Python, extensions and SSH keys |
| Windows without WSL        | Git only                    | Windows apps and WSL, in PowerShell           |

## Quick start

### Linux, macOS and WSL

Install Git, Python 3 and Zsh. On Ubuntu and Debian, including WSL:

```sh
sudo apt update
sudo apt install git python3 zsh
```

macOS has Zsh; `xcode-select --install` adds Git and Python 3.

Then, as your regular user and with the checkout under your home directory:

```sh
git clone https://github.com/gbgabiola/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
bash install.sh --dry-run
bash install.sh
zsh scripts/bootstrap.zsh
```

The installer asks before replacing an existing file and keeps the original in
`backup/`. `bootstrap.zsh` then detects your system and opens a menu of the
optional tools that fit it, with the version you have of each, to install,
update, switch or uninstall them. Its last step sets up your Git identity and SSH
keys, for a personal account and any organizations. See [Setup](docs/setup.md).

### Windows

In PowerShell, install Git, then open a new window and start the Windows setup:

```powershell
winget install --id Git.Git --exact --source winget
```

```powershell
git clone https://github.com/gbgabiola/dotfiles.git $HOME\.dotfiles
powershell -ExecutionPolicy Bypass -File $HOME\.dotfiles\setup.ps1
```

Its menu has the Windows apps, the shared Git settings, and Ubuntu on WSL, where
the steps above set up everything else.

## Commands

| Command                                       | Purpose                                                    |
| --------------------------------------------- | ---------------------------------------------------------- |
| `bash install.sh`                             | Link the dotfiles; `--dry-run` previews the changes        |
| `dotup`, or `zsh scripts/update.zsh`          | Pull the checkout with `--ff-only` and rerun the installer |
| `python3 restore.py backup/sync-…`            | Put back the files a sync replaced                         |
| `zsh scripts/bootstrap.zsh`                   | Install, update, switch or uninstall the optional tools    |
| `setup.ps1`, in PowerShell                    | Set up Windows apps, Git settings and WSL                  |
| `zsh scripts/ssh.zsh`                         | Set up Git identities and SSH keys per organization        |
| `python3 -B -m unittest discover -s tests -v` | Run the tests                                              |

See [Setup](docs/setup.md) for every script and [Development](docs/development.md)
for the tests.

## Documentation

- [Setup](docs/setup.md): install, personalize, optional tools, Windows apps, update, restore, and upgrades
- [Architecture](docs/architecture.md): layout, linking, restore, Zsh startup, and Git settings
- [Development](docs/development.md): setup, tests, formatting, and configuration files
- [Releasing](docs/releasing.md): pull requests, CI, Semantic Versioning, and release-please
- [Changelog](CHANGELOG.md), [Contributing](CONTRIBUTING.md), and [Security](SECURITY.md)

## Workflow

Branch from `main`, open a pull request with a
[Conventional Commits](https://www.conventionalcommits.org) title, and use
**Squash and merge** once the checks pass. release-please turns `fix`, `feat`,
and breaking changes into a release pull request; merging it tags `vX.Y.Z` and
publishes the release. See [Releasing](docs/releasing.md).

## Credits

- [@holman](https://github.com/holman)
- [@jldeen](https://github.com/jldeen)
- [@denysdovhan](https://github.com/denysdovhan)
- [@sapegin](https://github.com/sapegin)

## License

[MIT](LICENSE).
