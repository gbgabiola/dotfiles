# Contributing

These are G's personal dotfiles, so most changes come from G. Reports of bugs,
setup problems or mistakes in the documentation are welcome as
[issues](https://github.com/gbgabiola/dotfiles/issues).

To propose a change:

1. Follow [Development](docs/development.md) to set up the tests.
2. Branch from `main` and keep the change focused. Keep machine-specific
   values, such as names, email addresses and paths, out of tracked files.
3. Run the test suite and the shell syntax checks.
4. Open a pull request with a
   [Conventional Commits](https://www.conventionalcommits.org) title, such as
   `fix(zsh): skip insecure completion directories`. The title sets the next
   version; see [Releasing](docs/releasing.md).

Report security problems privately as described in [SECURITY.md](SECURITY.md).
