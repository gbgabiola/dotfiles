#!/usr/bin/env zsh
# Ask about installing or updating each Ubuntu command-line tool, then install
# the chosen ones together.

set -e
source "${0:A:h}/prompt.zsh"

if ! command -v apt-get >/dev/null 2>&1; then
  print -u2 'apt-get is required; this script supports Ubuntu only.'
  exit 1
fi

setopt extended_glob
packages=()
refreshed=0
install_gh=0

has_packages() {
  local package state
  for package in "$@"; do
    state=$(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null) || return 1
    [[ $state == installed ]] || return 1
  done
}

# List the packages that have a newer version in apt's package lists.
outdated_packages() {
  local package policy
  for package in "$@"; do
    policy=$(LC_ALL=C apt-cache policy "$package")
    [[ $policy == *'Installed: '(#b)([^$'\n']#)*'Candidate: '([^$'\n']#)* ]] || continue
    [[ $match[1] == $match[2] ]] || print -r -- "$package"
  done
}

# offer <description> <command> <package>...: an empty command checks only the
# packages. A command also finds tools installed without apt.
offer() {
  local description=$1 cmd=$2
  local -a outdated
  shift 2
  if has_packages "$@"; then
    outdated=(${(f)"$(outdated_packages "$@")"})
    if (( ! $#outdated )); then
      up_to_date "$description"
    elif confirm "Update $description?"; then
      packages+=($outdated)
    fi
  elif [[ -n $cmd ]] && command -v "$cmd" >/dev/null 2>&1; then
    already_installed "$description (not from apt, so updates are not checked)"
  elif confirm "Install $description?"; then
    packages+=("$@")
  fi
}

if confirm "Refresh apt's package lists first, to find the latest updates (uses sudo)?"; then
  sudo apt-get update
  refreshed=1
fi

offer 'build-essential (compilers for native npm packages)' '' build-essential
offer 'curl (downloads nvm)' curl curl
offer 'fd (finds files for the directory jumpers)' fdfind fd-find
if [[ -x $HOME/.fzf/install ]]; then
  offer_git_update 'fzf' "$HOME/.fzf"
  # Fetch the program that matches the updated checkout.
  if (( updated )); then
    "$HOME/.fzf/install" --bin
  fi
else
  offer 'fzf (fuzzy finder for the directory jumpers)' fzf fzf
fi
# https://github.com/pyenv/pyenv/wiki#suggested-build-environment
offer 'Python build libraries (needed by pyenv)' '' \
  make build-essential libssl-dev zlib1g-dev libbz2-dev libreadline-dev \
  libsqlite3-dev curl git libncursesw5-dev xz-utils tk-dev libxml2-dev \
  libxmlsec1-dev libffi-dev liblzma-dev libzstd-dev

if command -v gh >/dev/null 2>&1; then
  offer 'GitHub CLI' gh gh
elif confirm "Install GitHub CLI (adds GitHub's apt repository)?"; then
  install_gh=1
  command -v wget >/dev/null 2>&1 || packages+=(wget)
fi

if (( $#packages )); then
  (( refreshed )) || sudo apt-get update
  sudo apt-get install -y -- "${(u)packages[@]}"
fi

# https://github.com/cli/cli/blob/trunk/docs/install_linux.md#debian
if (( install_gh )); then
  keyring=/etc/apt/keyrings/githubcli-archive-keyring.gpg
  download=$(mktemp)
  trap 'rm -f -- "$download"' EXIT
  wget -nv -O "$download" https://cli.github.com/packages/githubcli-archive-keyring.gpg
  sudo install -D -m 644 -- "$download" "$keyring"
  print -r -- "deb [arch=$(dpkg --print-architecture) signed-by=$keyring] https://cli.github.com/packages stable main" |
    sudo tee /etc/apt/sources.list.d/github-cli.list >/dev/null
  sudo apt-get update
  sudo apt-get install -y gh
fi
