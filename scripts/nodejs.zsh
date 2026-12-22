#!/usr/bin/env zsh
# Ask about installing or updating nvm, then the current Node.js LTS release.

set -e
source "${0:A:h}/prompt.zsh"

nvm_version=v0.42.0
export NVM_DIR="${NVM_DIR:-$HOME/.nvm}"

if [[ -s "$NVM_DIR/nvm.sh" ]]; then
  offer_git_update 'nvm' "$NVM_DIR"
elif confirm 'Install nvm (Node.js version manager)?'; then
  installer=$(mktemp)
  trap 'rm -f -- "$installer"' EXIT
  curl -fsSL -o "$installer" "https://raw.githubusercontent.com/nvm-sh/nvm/$nvm_version/install.sh"
  mkdir -p -- "$NVM_DIR"
  PROFILE=/dev/null bash "$installer"
else
  print 'Skipping Node.js, which needs nvm.'
  exit 0
fi

source "$NVM_DIR/nvm.sh" --no-use
if ! lts=$(nvm version-remote --lts 2>/dev/null) || [[ $lts != v* ]]; then
  print -u2 'Could not look up the current Node.js LTS release.'
  exit 1
fi
default=$(nvm version default 2>/dev/null) || default=
if [[ $(nvm version "$lts" 2>/dev/null) == "$lts" ]]; then
  up_to_date "Node.js LTS $lts"
  exit 0
fi

if [[ $default == v* ]]; then
  confirm "Install Node.js LTS $lts next to your default, $default?" || exit 0
else
  confirm "Install Node.js LTS $lts?" || exit 0
fi
nvm install "$lts"
# A default such as lts/* already follows the new release.
if [[ $default == v* && $(nvm version default) != "$lts" ]] &&
  confirm "Use $lts by default in new shells?"; then
  nvm alias default "${lts#v}"
fi
