# Releasing

The repository follows [GitHub Flow](https://docs.github.com/en/get-started/using-github/github-flow)
and [Semantic Versioning](https://semver.org). Versions are set by
[release-please](https://github.com/googleapis/release-please) from pull
request titles; nothing is versioned by hand.

## Pull requests

1. Branch from `main` with a short, descriptive name such as `fix/zsh-completion`
   or `docs/setup-guide`.
2. Open a pull request to `main` with a
   [Conventional Commits](https://www.conventionalcommits.org) title, such as
   `fix(zsh): skip insecure completion directories`. The **Pull request**
   workflow rejects other titles.
3. Wait for the [checks](#continuous-integration).
4. Merge with **Squash and merge**. The pull request title and description
   become the single commit on `main`, and GitHub deletes the branch.

The `Protect main` ruleset enforces this on the default branch, with no bypass:
changes reach `main` only through a pull request, squash merging is the only
allowed method, history stays linear, the required checks must pass, and force
pushes and deletion are blocked. Branches don't need to be up to date with
`main` before merging.

## Continuous integration

| Workflow                              | Runs on                               | Job                                      |
| ------------------------------------- | ------------------------------------- | ---------------------------------------- |
| **Dotfiles validation** (`ci.yml`)    | Pull requests to and pushes to `main` | `validate`, `macos`, `debian`, `windows` |
| **Pull request** (`pull-request.yml`) | Pull request title and commit changes | `title`                                  |
| **Release** (`release.yml`)           | Pushes to `main`                      | `release-please`                         |

`validate` installs Vim and Zsh on Ubuntu 24.04, checks the shell syntax of the
installer and Zsh files, and runs the test suite. `macos` and `debian` do the
same on macOS and in a Debian container, then install and remove a real package.
`windows` checks and tests `setup.ps1`, then installs and removes a real app.
`title` checks that the pull request title follows Conventional Commits.
`validate`, `debian`, `windows` and `title` are required checks. `macos` is not,
because GitHub sometimes has no Mac available, so check its result before merging.

## Versions

The squash commit title decides the next version:

| Title                                                                         | Release           | Example       |
| ----------------------------------------------------------------------------- | ----------------- | ------------- |
| `fix:` or `perf:`                                                             | Patch             | 1.1.0 → 1.1.1 |
| `feat:`                                                                       | Minor             | 1.1.0 → 1.2.0 |
| `!` after the type, or a `BREAKING CHANGE:` footer                            | Major             | 1.1.0 → 2.0.0 |
| `docs:`, `chore:`, `ci:`, `build:`, `refactor:`, `test:`, `style:`, `revert:` | None on their own | —             |

Only releasable changes appear in `CHANGELOG.md`.

## Release flow

1. After each merge to `main`, the **Release** workflow runs release-please.
   When there are releasable changes, it opens or updates a pull request titled
   `chore(main): release X.Y.Z`, which bumps `.release-please-manifest.json`
   and adds the entries to `CHANGELOG.md`.
2. release-please acts as the **gbgabiola-release** GitHub App, so the release
   pull request is opened by `gbgabiola-release[bot]` and runs the required
   checks like any other pull request. Pull requests opened with the default
   workflow token wouldn't trigger them.
3. Review the release pull request and merge it with **Squash and merge**.
4. release-please tags the merge commit `vX.Y.Z` and publishes a GitHub release
   with the same notes.

The App's credentials are the `RELEASE_APP_CLIENT_ID` and
`RELEASE_APP_PRIVATE_KEY` repository secrets. The App needs read and write
access to contents, issues and pull requests, and the workflow limits each
token to this repository. The private key belongs to this repository's
installation only; rotate it in the App settings and replace the secret if it
leaks.

Don't edit versions, `CHANGELOG.md`, the manifest, or tags by hand. For a
deliberate version jump, set `release-as` in `release-please-config.json` for
one release and remove it afterwards.

## Release files

| File                            | Role                                                                         |
| ------------------------------- | ---------------------------------------------------------------------------- |
| `.github/workflows/release.yml` | Runs release-please with the release App token                               |
| `release-please-config.json`    | Release type `simple`, tags without a component, and the history start point |
| `.release-please-manifest.json` | The last released version; release-please reads and updates it               |
| `CHANGELOG.md`                  | Release notes                                                                |

The repository has no package manifest, so the manifest and the `vX.Y.Z` tags
record the version.

## Dependencies

Dependabot opens one grouped pull request a month for GitHub Actions, with
minor and patch updates only. Major updates are done by hand in their own pull
requests. Third-party actions are pinned to a full commit SHA.
