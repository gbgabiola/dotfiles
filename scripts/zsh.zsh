#!/usr/bin/env zsh
# Ask about installing or updating oh-my-zsh, Powerlevel10k and each Zsh plugin
# zsh/.zshrc uses.

set -e

source "${0:A:h}/prompt.zsh"
source "${0:A:h}/platform.zsh"

if ! command -v git >/dev/null 2>&1; then
  print -u2 -r -- "Git is required. $(install_hint 'sudo apt install git' 'xcode-select --install')"
  exit 1
fi

# Fresh installs use these releases.
powerlevel10k_version=v1.21.0
autosuggestions_version=v0.7.1
syntax_highlighting_version=0.8.0

zdotdir=${ZDOTDIR:-$HOME/.config/zsh}
oh_my_zsh=${ZSH:-$zdotdir/oh-my-zsh}
custom=${ZSH_CUSTOM:-$oh_my_zsh/custom}

# offer <name> <target> <url> [version]
offer() {
  local name=$1 target=$2 url=$3 version=$4
  if [[ -e $target || -L $target ]]; then
    offer_git_update "$name" "$target"
    return
  fi
  confirm "Install $name?" || return 0
  if [[ -n $version ]]; then
    git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$version" \
      -- "$url" "$target"
  else
    git clone --quiet -- "$url" "$target"
  fi
  print -r -- "Installed: $target"
}

offer 'oh-my-zsh' "$oh_my_zsh" https://github.com/ohmyzsh/ohmyzsh.git
# The rest load through oh-my-zsh, and cloning them first would block it.
if [[ ! -e $oh_my_zsh ]]; then
  print 'Skipping Powerlevel10k and the plugins, which need oh-my-zsh.'
  exit 0
fi
offer 'Powerlevel10k' "$custom/themes/powerlevel10k" \
  https://github.com/romkatv/powerlevel10k.git "$powerlevel10k_version"
offer 'zsh-autosuggestions' "$custom/plugins/zsh-autosuggestions" \
  https://github.com/zsh-users/zsh-autosuggestions.git "$autosuggestions_version"
offer 'zsh-syntax-highlighting' "$custom/plugins/zsh-syntax-highlighting" \
  https://github.com/zsh-users/zsh-syntax-highlighting.git "$syntax_highlighting_version"
