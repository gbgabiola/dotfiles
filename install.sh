#!/usr/bin/env bash
# Link dotfiles from this checkout. Pass sync.py arguments through unchanged.
set -euo pipefail

if (( EUID == 0 )); then
  printf 'Run this installer as your regular user, without sudo.\n' >&2
  exit 1
fi

system=$(uname -s)
case $system in
  MINGW* | MSYS* | CYGWIN*)
    printf 'This installer needs Linux or macOS. In PowerShell, run setup.ps1 instead,\nor run this installer inside WSL.\n' >&2
    exit 1
    ;;
esac

if ! command -v python3 >/dev/null 2>&1; then
  if [[ $system == Darwin ]]; then
    hint='with: xcode-select --install'
  elif command -v apt-get >/dev/null 2>&1; then
    hint='with: sudo apt install python3'
  else
    hint="with your system's package manager."
  fi
  printf 'Python 3 is required. Install it %s\n' "$hint" >&2
  exit 1
fi

repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
exec python3 "$repo_dir/sync.py" "$@"
