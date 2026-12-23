# Interactive helpers. The fuzzy finders need fd and fzf; cpwd uses
# oh-my-zsh's clipcopy. The `function` keyword keeps an existing alias with the
# same name from breaking these definitions.

# Find the Windows user profile once per session. Set WINHOME in ~/.localrc
# to skip detection.
function _winhome {
  [[ -n $WINHOME ]] && return
  local profile
  profile=$(cd / && cmd.exe /c 'echo %USERPROFILE%' 2>/dev/null) || return 1
  profile=${profile%$'\r'}
  [[ -n $profile ]] || return 1
  WINHOME=$(wslpath "$profile") || return 1
}

# Go to the Windows user profile
function win {
  _winhome && cd -- "$WINHOME"
}

# Delete forever
function dlf {
  if [[ $# -eq 0 ]]; then
    echo 'Error: expected dir or file (1) as arg'
    return 1
  fi
  read -k1 "REPLY?Permanently delete $1? (y/n) "
  echo
  if [[ $REPLY =~ ^[Yy]$ ]]; then
    rm -rf -- "$1"
  fi
}

# Copy pwd
function cpwd {
  pwd | tr -d '\n' | clipcopy
}

# Copy multiple
function cpm {
  local results=("${(@f)$(fzf -m)}")
  [[ -n ${results[1]} ]] && cp -r -- "${results[@]}" "$1"
}

# Move multiple
function mvm {
  local results=("${(@f)$(fzf -m)}") file
  [[ -n ${results[1]} ]] || return
  for file in "${results[@]}"; do
    mv -- "$file" "$1"
  done
}

# Open VS Code with each file
function vs {
  local file
  for file in "$@"; do
    code "$file"
  done
}

# Fuzzy cd helpers. Each passes its optional argument to fzf; cancelling fzf
# keeps the current directory.

# Super cd from current
function s {
  local result
  result=$(fd -t d . | fzf $1)
  [[ -n $result ]] && cd -- "$result"
}

# Super cd from current, show hidden
function s. {
  local result
  result=$(fd -H -t d . | fzf $1)
  [[ -n $result ]] && cd -- "$result"
}

# Skip Windows drives under WSL and the second copy of the disk on macOS.
_root_excludes=(-E /mnt/c -E /System/Volumes)

# Root super cd
function s/ {
  local result
  result=$(fd -t d $_root_excludes . / | fzf $1)
  [[ -n $result ]] && cd -- "$result"
}

# Root super cd exact
function s/x {
  local result
  result=$(fd -t d $_root_excludes . / | fzf -e $1)
  [[ -n $result ]] && cd -- "$result"
}

# Super cd windows
function s/w {
  local result
  _winhome || return
  result=$(fd -t d . "$WINHOME" | fzf $1)
  [[ -n $result ]] && cd -- "$result"
}

# Super cd pictures
function s.p {
  local result
  result=$(fd -t d . "$HOME/pictures" | fzf $1)
  [[ -n $result ]] && cd -- "$result"
}

# Super cd music
function s.m {
  local result
  result=$(fd -t d . "$HOME/music" | fzf $1)
  [[ -n $result ]] && cd -- "$result"
}
