#!/usr/bin/env zsh
# Check this system's packages for real: every package in scripts/tools.tsv
# exists, and fd installs, is detected and uninstalls. CI runs this on macOS and
# Debian. It changes the machine, so it refuses to run anywhere else.

set -e
if [[ -z $CI ]]; then
  print -u2 'This installs and removes packages, so it only runs in CI.'
  exit 1
fi

scripts=${0:A:h:h}/scripts
source "$scripts/platform.zsh"
source "$scripts/installers.zsh"
read_tools $package_manager 0
print -r -- "$system_name, using $package_manager"

case $package_manager in
  apt) apt-get install --simulate -- ${=${(M)package_of:#apt:*}#apt:} >/dev/null ;;
  brew)
    brew info --formula ${${=${(M)package_of:#brew:*}#brew:}:#homebrew} >/dev/null
    brew info --cask ${${(M)package_of:#cask:*}#cask:} >/dev/null ;;
  *) print -u2 'There is no supported package manager here.'; exit 1 ;;
esac
print 'Every package exists.'

# Print what detect.py says about each package, and put fd's state in REPLY.
detect() {
  local found=$(mktemp -d)
  python3 -B "$scripts/detect.py" "$found" --packages $package_manager
  cat "$found"/*.tsv | cut -f1-4
  REPLY=$(cat "$found"/*.tsv | awk -F'\t' '$1 == "fd" { print $3 }')
  rm -r -- "$found"
}

expect() {
  detect
  [[ $REPLY == $~1 ]] && return
  print -u2 -r -- "fd is '$REPLY' instead of '$1'."
  exit 1
}

expect new
zsh "$scripts/tool.zsh" install fd
expect ok
zsh "$scripts/tool.zsh" uninstall fd
expect new
print 'fd was installed, detected and uninstalled.'
