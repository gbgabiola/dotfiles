#
# ~/.config/zsh/.zshrc
#

# Powerlevel10k instant prompt. Keep this near the top; anything that may ask
# for input must run above it.
if [[ -r "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh" ]]; then
  source "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh"
fi

# ------------------------------------------------------------------------------
# Environment
# ------------------------------------------------------------------------------

# Find the checkout even when this file is a symlink.
if [[ -z $DOTFILES ]]; then
  DOTFILES=${${(%):-%x}:A:h:h}
  [[ -f "$DOTFILES/sync.py" ]] || DOTFILES="$HOME/.dotfiles"
fi
export DOTFILES

ZDOTDIR=${ZDOTDIR:-$HOME/.config/zsh}
HISTFILE="$ZDOTDIR/.zsh_history"

# Zsh ties the path array to PATH. Keep the first occurrence of each entry.
typeset -U path
# Homebrew's folder on Apple Silicon Macs isn't on PATH by default.
if [[ -x /opt/homebrew/bin/brew ]]; then
  path=(/opt/homebrew/bin /opt/homebrew/sbin $path)
  fpath=(/opt/homebrew/share/zsh/site-functions $fpath)
fi
for dir in "$HOME/.npm-global/bin" "$HOME/.local/bin" "$HOME/.bin"; do
  [[ -d "$dir" ]] && path=("$dir" $path)
done
unset dir

if [[ -d "$HOME/.npm-global/lib/node_modules" ]]; then
  node_modules="$HOME/.npm-global/lib/node_modules"
  if [[ ":$NODE_PATH:" != *":$node_modules:"* ]]; then
    export NODE_PATH="${NODE_PATH:+$NODE_PATH:}$node_modules"
  fi
  unset node_modules
fi

export PAGER='less'
less_opts=(
  # Quit if entire file fits on first screen.
  --quit-if-one-screen
  # Ignore case in searches that do not contain uppercase.
  --ignore-case
  # Allow ANSI colour escapes, but no other escapes.
  --RAW-CONTROL-CHARS
  # Quiet the terminal bell when scrolling past the end of the buffer.
  --quiet
  # Do not complain when we are on a dumb terminal.
  --dumb
)
export LESS="${less_opts[*]}"
unset less_opts

# Look commands up with `command -v`, not $commands: after PATH changes, reading
# $commands rehashes every PATH entry, including slow Windows ones under WSL.

# Keep a caller-provided editor, otherwise use an installed terminal editor.
if [[ -z $EDITOR ]]; then
  if command -v vim >/dev/null; then
    EDITOR=vim
  else
    EDITOR=vi
  fi
fi
export EDITOR

if [[ -t 0 ]] && gpg_tty=$(tty); then
  export GPG_TTY="$gpg_tty"
fi
unset gpg_tty

# WSL login shells do not always set the systemd user runtime directory.
if [[ -z $XDG_RUNTIME_DIR && -d /run/user/$UID ]]; then
  export XDG_RUNTIME_DIR="/run/user/$UID"
fi
command -v wslview >/dev/null && export BROWSER=wslview

# ------------------------------------------------------------------------------
# oh-my-zsh
# ------------------------------------------------------------------------------

export ZSH="${ZSH:-$ZDOTDIR/oh-my-zsh}"
ZSH_CUSTOM="${ZSH_CUSTOM:-$ZSH/custom}"

# Use Powerlevel10k and optional plugins only when installed (see
# scripts/zsh.zsh), so a missing download does not print errors at startup.
if [[ -r "$ZSH_CUSTOM/themes/powerlevel10k/powerlevel10k.zsh-theme" ]]; then
  ZSH_THEME="powerlevel10k/powerlevel10k"
else
  ZSH_THEME="robbyrussell"
fi
plugins=(git)
for plugin in zsh-autosuggestions zsh-syntax-highlighting; do
  [[ -d "$ZSH_CUSTOM/plugins/$plugin" ]] && plugins+=("$plugin")
done
unset plugin

# autojump adds its completion directory to fpath, so load it before compinit.
[[ -s "$HOME/.autojump/etc/profile.d/autojump.sh" ]] && source "$HOME/.autojump/etc/profile.d/autojump.sh"

if [[ -r "$ZSH/oh-my-zsh.sh" ]]; then
  source "$ZSH/oh-my-zsh.sh"
else
  # -i skips completion directories other users can write to instead of
  # prompting about them on every start, as oh-my-zsh does.
  autoload -Uz compinit && compinit -i -d "$ZDOTDIR/.zcompdump"
fi

# To customize the prompt, run `p10k configure` or edit $ZDOTDIR/.p10k.zsh.
[[ "$ZSH_THEME" == powerlevel10k/* && -r "$ZDOTDIR/.p10k.zsh" ]] && source "$ZDOTDIR/.p10k.zsh"

# ------------------------------------------------------------------------------
# Language tools, loaded only when installed
# ------------------------------------------------------------------------------

export NVM_DIR="${NVM_DIR:-$HOME/.nvm}"
# Loading nvm.sh adds a few tenths of a second to every start, so put the
# pinned default on PATH directly and load nvm the first time it runs. Change
# the default with `nvm alias default <version>`.
if [[ -s "$NVM_DIR/nvm.sh" ]]; then
  function nvm {
    unfunction nvm
    source "$NVM_DIR/nvm.sh" --no-use
    [[ -r "$NVM_DIR/bash_completion" ]] && source "$NVM_DIR/bash_completion"
    nvm "$@"
  }
  nvm_default_dir=
  if [[ -r "$NVM_DIR/alias/default" ]]; then
    nvm_default_dir="$NVM_DIR/versions/node/v$(<"$NVM_DIR/alias/default")"
    nvm_default_dir=${nvm_default_dir/vv/v}
  fi
  if [[ -n $nvm_default_dir && -x "$nvm_default_dir/bin/node" ]]; then
    export NVM_BIN="$nvm_default_dir/bin" NVM_INC="$nvm_default_dir/include/node"
    path=("$NVM_BIN" $path)
  else
    nvm use --silent default >/dev/null 2>&1
  fi
  unset nvm_default_dir
fi

# pnpm's folder on Linux, then on macOS.
for dir in "$HOME/.local/share/pnpm" "$HOME/Library/pnpm"; do
  if [[ -d "$dir" ]]; then
    export PNPM_HOME="$dir"
    path=("$PNPM_HOME/bin" $path)
  fi
done
unset dir

# pyenv: the same PATH entries as `pyenv init --path`, without its rehash on
# every start. pip installs rehash on their own.
export PYENV_ROOT="${PYENV_ROOT:-$HOME/.pyenv}"
if [[ -x "$PYENV_ROOT/bin/pyenv" ]]; then
  path=("$PYENV_ROOT/shims" "$PYENV_ROOT/bin" $path)
fi

# rbenv: put the shims on PATH now and load the shell integration, which
# `rbenv shell` and completion need, the first time rbenv runs.
export RBENV_ROOT="${RBENV_ROOT:-$HOME/.rbenv}"
if [[ -x "$RBENV_ROOT/bin/rbenv" ]]; then
  path=("$RBENV_ROOT/shims" "$RBENV_ROOT/bin" $path)
  export RBENV_SHELL=zsh
  function rbenv {
    unfunction rbenv
    eval "$(command rbenv init - --no-rehash zsh)"
    rbenv "$@"
  }
fi

# ------------------------------------------------------------------------------
# Search tools, aliases and functions
# ------------------------------------------------------------------------------

# fzf's key bindings, from its Git repository, Homebrew or apt.
if [[ -r "$HOME/.fzf.zsh" ]]; then
  source "$HOME/.fzf.zsh"
else
  for dir in /opt/homebrew/opt/fzf/shell /usr/local/opt/fzf/shell /usr/share/doc/fzf/examples; do
    [[ -r "$dir/key-bindings.zsh" ]] || continue
    source "$dir/key-bindings.zsh"
    [[ -r "$dir/completion.zsh" ]] && source "$dir/completion.zsh"
    break
  done
  unset dir
fi
export FZF_DEFAULT_OPTS="$FZF_DEFAULT_OPTS
--color fg:242,bg:233,hl:65,fg+:15,bg+:234,hl+:108
--color info:108,prompt:109,spinner:108,pointer:168,marker:168
"

for file in "$ZDOTDIR/aliases.zsh" "$ZDOTDIR/functions.zsh"; do
  [[ -r "$file" ]] && source "$file"
done
unset file

# Machine-specific overrides run last.
if [[ -r "$HOME/.localrc" ]]; then
  source "$HOME/.localrc"
fi
