# Shared by the setup scripts, which source this file.

# Ask a yes/no question. Enter means no, and running out of input stops the
# script.
confirm() {
  local answer
  print -rn -- "$1 [y/N] "
  if ! read -r answer; then
    print
    print -u2 'No answer received; stopping.'
    exit 1
  fi
  [[ ${(L)answer} == (y|yes) ]]
}

already_installed() {
  print -r -- "Already installed: $1"
}

up_to_date() {
  print -r -- "Up to date: $1"
}

# newer_than <version> <other>: compare versions, ignoring a leading v.
autoload -Uz is-at-least
newer_than() {
  ! is-at-least "${1#v}" "${2#v}"
}

# Ask to update a tool installed as a Git checkout. A checkout of a release tag
# moves to the newest release; one on a branch pulls that branch. Sets updated
# to 1 after an update.
offer_git_update() {
  local name=$1 dir=$2 branch current latest
  local -a depth
  updated=0

  if [[ ! -e $dir/.git ]]; then
    already_installed "$name (not a Git checkout, so updates are not checked)"
    return
  fi

  if branch=$(git -C "$dir" symbolic-ref -q --short HEAD); then
    latest=$(GIT_TERMINAL_PROMPT=0 git -C "$dir" ls-remote origin "refs/heads/$branch" 2>/dev/null) || latest=
    latest=${latest%%[[:space:]]*}
    if [[ -z $latest ]]; then
      print -u2 -r -- "Could not check $name for updates."
    elif git -C "$dir" merge-base --is-ancestor "$latest" HEAD 2>/dev/null; then
      up_to_date "$name"
    elif confirm "Update $name to the latest commit?"; then
      git -C "$dir" pull --quiet --ff-only origin "$branch"
      updated=1
    fi
    return
  fi

  if ! current=$(git -C "$dir" describe --tags --exact-match 2>/dev/null); then
    already_installed "$name (not on a release, so updates are not checked)"
    return
  fi
  latest=$(GIT_TERMINAL_PROMPT=0 git -C "$dir" ls-remote --tags --refs --sort=-v:refname origin 2>/dev/null |
    sed -n -E 's|.*refs/tags/(v?[0-9]+(\.[0-9]+)+)$|\1|p' | sed -n 1p)
  if [[ -z $latest ]]; then
    print -u2 -r -- "Could not check $name for updates."
  elif ! newer_than "$latest" "$current"; then
    up_to_date "$name $current"
  elif confirm "Update $name from $current to $latest?"; then
    # Keep a shallow clone shallow, and a full one full.
    [[ $(git -C "$dir" rev-parse --is-shallow-repository) == true ]] && depth=(--depth 1)
    git -C "$dir" fetch --quiet $depth origin "refs/tags/${latest}:refs/tags/${latest}"
    git -C "$dir" -c advice.detachedHead=false checkout --quiet "$latest"
    updated=1
  fi
}
