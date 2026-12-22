#!/usr/bin/env zsh
# Ask about installing or updating pyenv, then about Python releases: a newer
# patch for each installed 3.x version, and the default version below.

set -e
source "${0:A:h}/prompt.zsh"

python_version=${1:-3.15}
if (( $# > 1 )) || [[ ! $python_version =~ '^3\.[0-9]+(\.[0-9]+)?$' ]]; then
  print -u2 'Usage: zsh scripts/python.zsh [3.minor[.patch]]'
  exit 2
fi

pyenv_version=v2.9.1
export PYENV_ROOT="${PYENV_ROOT:-$HOME/.pyenv}"

if [[ -x "$PYENV_ROOT/bin/pyenv" ]]; then
  pyenv_bin="$PYENV_ROOT/bin/pyenv"
  offer_git_update 'pyenv' "$PYENV_ROOT"
elif command -v pyenv >/dev/null 2>&1; then
  pyenv_bin=$(command -v pyenv)
elif [[ -e "$PYENV_ROOT" || -L "$PYENV_ROOT" ]]; then
  print -u2 -- "Cannot install pyenv over $PYENV_ROOT. Choose a different PYENV_ROOT."
  exit 1
elif ! confirm 'Install pyenv (Python version manager)?'; then
  print 'Skipping Python, which needs pyenv.'
  exit 0
else
  git clone --depth 1 --branch "$pyenv_version" https://github.com/pyenv/pyenv.git "$PYENV_ROOT"
  pyenv_bin="$PYENV_ROOT/bin/pyenv"
fi

# newest_installed <3.minor>
newest_installed() {
  "$pyenv_bin" versions --bare | sed -n "/^${1//./\\.}\\.[0-9][0-9]*$/p" | sort -V | sed -n '$p'
}

offer_python() {
  local release current question
  if ! release=$("$pyenv_bin" latest -k "$1"); then
    print -u2 -- "Update your pyenv installation or choose a known Python version."
    exit 1
  fi
  if "$pyenv_bin" prefix "$release" >/dev/null 2>&1; then
    up_to_date "Python $release"
    return
  fi
  question="Build and install Python $release"
  current=$(newest_installed "${(j:.:)${(s:.:)1}[1,2]}")
  [[ -n $current ]] && question+=" next to $current"
  confirm "$question? This can take several minutes." || return 0
  "$pyenv_bin" install -s "$release"
  print -r -- "Python $release is installed. Run 'pyenv local $release' in a project to select it, or 'pyenv global $release' to use it everywhere."
}

versions=("$python_version")
if (( $# == 0 )); then
  versions=(${(f)"$("$pyenv_bin" versions --bare | sed -n 's/^\(3\.[0-9]*\)\.[0-9]*$/\1/p')"} $versions)
fi
for version in ${(u)versions}; do
  offer_python "$version"
done
