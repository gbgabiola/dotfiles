# gbgabiola's dotfiles

[![Dotfiles validation](https://github.com/gbgabiola/dotfiles/actions/workflows/ci.yml/badge.svg)](https://github.com/gbgabiola/dotfiles/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/gbgabiola/dotfiles?color=006a60)](https://github.com/gbgabiola/dotfiles/releases/latest)
[![README views](https://hits.sh/github.com/gbgabiola/dotfiles.svg?label=README%20views&color=006a60)](https://hits.sh/github.com/gbgabiola/dotfiles/)

Personal shell, Git, editor, and terminal settings for Ubuntu on WSL 2. Native
Ubuntu uses the same Linux setup. macOS and other Linux distributions are
untested.

A small Python installer links the Zsh (oh-my-zsh and Powerlevel10k), Git and
Vim settings into place. The VS Code, Windows Terminal and WSL settings are
references to merge by hand.

## Quick start

Run these commands in Ubuntu as your regular user, with the checkout under your
Linux home directory:

```sh
sudo apt update
sudo apt install git python3 zsh
git clone https://github.com/gbgabiola/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
bash install.sh --dry-run
bash install.sh
```

The installer asks before replacing an existing file and keeps the original in
`backup/`. Then set your Git identity in `~/.gitconfig` and, optionally,
install oh-my-zsh and the prompt with `zsh scripts/zsh.zsh`. See
[Setup](docs/setup.md).

## Commands

| Command                                            | Purpose                                                    |
| -------------------------------------------------- | ---------------------------------------------------------- |
| `bash install.sh`                                  | Link the dotfiles; `--dry-run` previews the changes        |
| `zsh scripts/update.zsh`                           | Pull the checkout with `--ff-only` and rerun the installer |
| `python3 restore.py backup/sync-…`                 | Put back the files a sync replaced                         |
| `zsh scripts/zsh.zsh`                              | Install oh-my-zsh, Powerlevel10k and the Zsh plugins       |
| `zsh scripts/nodejs.zsh`, `zsh scripts/python.zsh` | Install Node.js with nvm, or Python with pyenv             |
| `zsh scripts/vscode.zsh`                           | Choose VS Code extensions to install inside WSL            |
| `python3 -B -m unittest discover -s tests -v`      | Run the tests                                              |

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
