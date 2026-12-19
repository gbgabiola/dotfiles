#!/usr/bin/env zsh
# Install oh-my-zsh, Powerlevel10k and the Zsh plugins zsh/.zshrc uses.
# Existing installations are left untouched.

set -e

if ! read -r 'answer?Install oh-my-zsh, Powerlevel10k and Zsh plugins? [y/N] '; then
  print -u2 'No answer received; nothing was installed.'
  exit 1
fi
if [[ $answer != [yY] ]]; then
  exit 0
fi

if ! command -v git >/dev/null 2>&1; then
  print -u2 'Git is required. On Ubuntu, install it with: sudo apt install git'
  exit 1
fi

# Fresh installs use these releases; oh-my-zsh updates itself.
powerlevel10k_version=v1.21.0
autosuggestions_version=v0.7.1
syntax_highlighting_version=0.8.0

zdotdir=${ZDOTDIR:-$HOME/.config/zsh}
oh_my_zsh=${ZSH:-$zdotdir/oh-my-zsh}
custom=${ZSH_CUSTOM:-$oh_my_zsh/custom}

clone() {
  local target=$1 url=$2 version=$3
  if [[ -e $target || -L $target ]]; then
    print -r -- "Already installed: $target"
    return
  fi
  if [[ -n $version ]]; then
    git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$version" \
      -- "$url" "$target"
  else
    git clone --quiet -- "$url" "$target"
  fi
  print -r -- "Installed: $target"
}

clone "$oh_my_zsh" https://github.com/ohmyzsh/ohmyzsh.git
clone "$custom/themes/powerlevel10k" \
  https://github.com/romkatv/powerlevel10k.git "$powerlevel10k_version"
clone "$custom/plugins/zsh-autosuggestions" \
  https://github.com/zsh-users/zsh-autosuggestions.git "$autosuggestions_version"
clone "$custom/plugins/zsh-syntax-highlighting" \
  https://github.com/zsh-users/zsh-syntax-highlighting.git "$syntax_highlighting_version"

print 'Open a new Zsh session to load them. Powerlevel10k needs a Nerd Font.'
