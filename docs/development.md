# Development

## Setup

Clone the repository and install the tools the tests use:

```sh
sudo apt install bash git python3 vim zsh
```

macOS has all of them after `xcode-select --install`.

The repository has no package manager or build step. Python 3, Bash and Zsh
run everything.

## Testing

CI runs the tests and syntax checks below on each pull request; see
[Releasing](releasing.md#continuous-integration).

Run the suite from the checkout as a regular user, so the installer
integration tests run:

```sh
python3 -B -m unittest discover -s tests -v
```

- Tests use temporary home directories and copies of the checkout, and stub
  privileged commands, so they don't touch your real setup.
- They cover linking, restore, the installer and updater, the Zsh and Git
  settings, the setup scripts, and that the VS Code and Windows Terminal JSON
  files parse without duplicate keys. Run them after editing those files.

`tests/check_packages.zsh` is separate: on the macOS and Debian machines in CI
it installs, detects and uninstalls a real package. It refuses to run elsewhere.
Homebrew's own installer, the Mac apps and `sudo` password prompts are not
covered by any test.

To check shell syntax the way CI does:

```sh
bash -n install.sh
for file in home/.zshenv zsh/.zshenv zsh/.zshrc zsh/*.zsh scripts/*.zsh; do
  zsh -n "$file"
done
```

## Formatting and linting

- `.editorconfig` sets UTF-8, LF line endings and a final newline, with
  2-space indentation for shell and JSON and 4 spaces for Python.
- `.prettierrc.json` sets single quotes for editors that format on save with
  Prettier, such as the VS Code settings here. `.prettierignore` skips the
  files release-please writes.
- The repository has no linter; CI checks shell syntax with `bash -n` and
  `zsh -n`.
- Keep machine-specific values out of tracked files; they belong in
  `~/.localrc` and `~/.gitconfig`.

## Configuration files

| File                            | Purpose                                                 |
| ------------------------------- | ------------------------------------------------------- |
| `.editorconfig`                 | Editor formatting rules                                 |
| `.prettierrc.json`              | Prettier formatting rules                               |
| `.prettierignore`               | Files Prettier leaves alone                             |
| `.gitignore`                    | Snapshots, local overrides, caches and editor state     |
| `release-please-config.json`    | How release-please versions and tags releases           |
| `.release-please-manifest.json` | The current released version, updated by release-please |
| `.github/dependabot.yml`        | Monthly GitHub Actions update pull requests             |
| `.github/workflows/`            | Validation, pull request title and release workflows    |
| `tests/`                        | The `unittest` suite                                    |
