#!/usr/bin/env zsh
# Install, update, switch or uninstall one tool. bootstrap.zsh runs this for
# each choice made in its menu.

set -e
scripts_dir=${0:A:h}
source "$scripts_dir/platform.zsh"
source "$scripts_dir/installers.zsh"

usage() {
  print -u2 'Usage: zsh scripts/tool.zsh install <tool> [version]
       zsh scripts/tool.zsh install node|python [--default] <version>...
       zsh scripts/tool.zsh uninstall <tool> [version]...
       zsh scripts/tool.zsh copy-packages <from> <to> <package>...

Without a version, install gets the latest one. The names are the ids in
scripts/tools.tsv; VS Code extensions start with vscode:.'
  exit 2
}

fail() {
  print -u2 -r -- "$1"
  exit 1
}

export NVM_DIR="${NVM_DIR:-$HOME/.nvm}"
export PYENV_ROOT="${PYENV_ROOT:-$HOME/.pyenv}"
zdotdir=${ZDOTDIR:-$HOME/.config/zsh}
oh_my_zsh=${ZSH:-$zdotdir/oh-my-zsh}
custom=${ZSH_CUSTOM:-$oh_my_zsh/custom}

typeset -A repositories directories markers
repositories=(
  fzf https://github.com/junegunn/fzf.git
  oh-my-zsh https://github.com/ohmyzsh/ohmyzsh.git
  powerlevel10k https://github.com/romkatv/powerlevel10k.git
  zsh-autosuggestions https://github.com/zsh-users/zsh-autosuggestions.git
  zsh-syntax-highlighting https://github.com/zsh-users/zsh-syntax-highlighting.git
  nvm https://github.com/nvm-sh/nvm.git
  pyenv https://github.com/pyenv/pyenv.git
)
directories=(
  fzf "$HOME/.fzf"
  oh-my-zsh "$oh_my_zsh"
  powerlevel10k "$custom/themes/powerlevel10k"
  zsh-autosuggestions "$custom/plugins/zsh-autosuggestions"
  zsh-syntax-highlighting "$custom/plugins/zsh-syntax-highlighting"
  nvm "$NVM_DIR"
  pyenv "$PYENV_ROOT"
)
# A file that shows a directory really holds the tool, checked before deleting.
markers=(
  fzf install
  oh-my-zsh oh-my-zsh.sh
  powerlevel10k powerlevel10k.zsh-theme
  zsh-autosuggestions zsh-autosuggestions.zsh
  zsh-syntax-highlighting zsh-syntax-highlighting.zsh
  nvm nvm.sh
  pyenv bin/pyenv
)
read_tools $package_manager $wsl

# release_tag <url> <version>: print the tag, which may start with v.
release_tag() {
  local tag
  tag=$(GIT_TERMINAL_PROMPT=0 git ls-remote --tags --refs "$1" "refs/tags/v$2" "refs/tags/$2" |
    sed -n '1s|.*refs/tags/||p')
  [[ -n $tag ]] || fail "There is no release $2 in $1."
  print -r -- "$tag"
}

latest_release() {
  GIT_TERMINAL_PROMPT=0 git ls-remote --tags --refs --sort=-v:refname "$1" |
    sed -n -E 's|.*refs/tags/v?([0-9]+(\.[0-9]+)+)$|\1|p' | sed -n 1p
}

# install_git_tool <tool> [version]: a checkout on a branch updates by pulling
# it; choosing a version moves the checkout to that release.
install_git_tool() {
  local tool=$1 version=$2 url=$repositories[$1] dir=$directories[$1] tag
  local -a depth
  if [[ -e $dir || -L $dir ]]; then
    [[ -e $dir/.git ]] || fail "$dir is not a Git checkout, so it can't be updated here."
    if [[ -z $version ]] && git -C "$dir" symbolic-ref -q HEAD >/dev/null; then
      git -C "$dir" pull --ff-only origin "$(git -C "$dir" symbolic-ref --short HEAD)"
    else
      tag=$(release_tag "$url" "${version:-$(latest_release "$url")}")
      # Keep a shallow clone shallow, and a full one full.
      [[ $(git -C "$dir" rev-parse --is-shallow-repository) == true ]] && depth=(--depth 1)
      git -C "$dir" fetch $depth origin "refs/tags/${tag}:refs/tags/${tag}"
      git -C "$dir" -c advice.detachedHead=false checkout "$tag"
    fi
  else
    [[ -n $version ]] || version=$(latest_release "$url")
    if [[ -z $version ]]; then
      git clone -- "$url" "$dir"
    else
      tag=$(release_tag "$url" "$version")
      if [[ $tool == nvm ]]; then
        install_nvm "$tag"
      else
        git -c advice.detachedHead=false clone --depth 1 --branch "$tag" -- "$url" "$dir"
      fi
    fi
  fi
  # Fetch the program that matches the checkout.
  if [[ $tool == fzf ]]; then
    "$dir/install" --bin
  fi
}

uninstall_git_tool() {
  local tool=$1 dir=$directories[$1] changes saved
  local -a own
  [[ -f $dir/$markers[$tool] && ! -L $dir ]] || fail "$dir doesn't look like $tool, so it was left alone."
  if [[ -e $dir/.git ]]; then
    changes=$(git -C "$dir" status --porcelain)
    [[ -z $changes ]] || fail "$dir has local changes, so it was left alone:"$'\n'"$changes"
  fi
  # Keep themes, plugins and settings written by hand.
  if [[ $tool == oh-my-zsh && -d $dir/custom && -e $dir/.git ]]; then
    own=(${(f)"$(git -C "$dir" ls-files --others -- custom)"})
    own=(${own:#custom/(themes/powerlevel10k|plugins/zsh-autosuggestions|plugins/zsh-syntax-highlighting)/*})
    if (( $#own )); then
      saved="$dir-custom-$(date +%Y%m%d-%H%M%S)"
      mv -- "$dir/custom" "$saved"
      print -r -- "Your own files in custom/ are now in $saved"
    fi
  fi
  rm -rf -- "$dir"
  if [[ $tool == fzf ]]; then
    rm -f -- "$HOME/.fzf.zsh" "$HOME/.fzf.bash"
  fi
  print -r -- "Removed $dir"
}

install_apt_tool() {
  if [[ $1 == gh ]] && ! command -v gh >/dev/null 2>&1; then
    command -v wget >/dev/null 2>&1 || sudo apt-get install -y wget
    install_github_cli
  else
    sudo apt-get install -y -- ${=package_of[$1]#apt:}
  fi
}

uninstall_apt_tool() {
  local package=${package_of[$1]#apt:}
  local -a removals others
  # apt also removes whatever depends on a package, so stop if anything does.
  removals=(${(f)"$(LC_ALL=C apt-get -s remove -- "$package" | sed -n 's/^Remv \([^ ]*\).*/\1/p')"})
  (( $#removals )) || fail "apt did not install $package, so it was left alone."
  others=(${removals:#$package})
  (( ! $#others )) || fail "Removing $package would also remove: $others"
  sudo apt-get remove -y -- "$package"
}

need_homebrew() {
  command -v brew >/dev/null 2>&1 || fail 'Homebrew was not found. Install it first.'
}

# install_brew_package <--formula|--cask> <name>...
install_brew_package() {
  local kind=$1 name
  local -a missing present
  shift
  need_homebrew
  for name in "$@"; do
    if brew list $kind "$name" >/dev/null 2>&1; then present+=($name); else missing+=($name); fi
  done
  if (( $#missing )); then brew install $kind $missing; fi
  if (( $#present )); then brew upgrade $kind $present; fi
}

# Homebrew refuses to remove a formula that others need.
uninstall_brew_package() {
  need_homebrew
  brew uninstall "$@"
}

load_nvm() {
  [[ -s $NVM_DIR/nvm.sh ]] || fail "nvm was not found in $NVM_DIR."
  source "$NVM_DIR/nvm.sh" --no-use
  # nvm won't uninstall the version the calling shell put on PATH.
  nvm deactivate >/dev/null 2>&1 || true
}

# Keep the default an exact version, which zsh/.zshrc loads fastest.
set_node_default() {
  local version=$(nvm version "$1")
  [[ $version == v* ]] || return 0
  if [[ $(nvm version default 2>/dev/null) != "$version" ]]; then
    nvm alias default "${version#v}" >/dev/null
  fi
  print -r -- "Node.js $version is the default in new shells."
}

install_node() {
  local version make_default=0
  if [[ $1 == --default ]]; then
    make_default=1
    shift
  fi
  load_nvm
  [[ $(nvm version default 2>/dev/null) == v* ]] || make_default=1
  for version in "$@"; do
    nvm install "$version"
  done
  if (( make_default )); then
    set_node_default "$1"
  fi
}

uninstall_node() {
  local version
  load_nvm
  for version in "$@"; do
    nvm uninstall "$version"
  done
  if [[ $(nvm version default 2>/dev/null) != v* ]]; then
    set_node_default node
  fi
}

# copy_packages <from> <to> <package>...: one at a time, so a package that no
# longer installs doesn't stop the rest.
copy_packages() {
  local from=$1 to=$2 package
  local -a failed
  shift 2
  load_nvm
  print -r -- "Copying from Node.js $from to $to"
  for package in "$@"; do
    nvm exec --silent "$to" npm install --global "$package" </dev/null || failed+=("$package")
  done
  (( ! $#failed )) || fail "Could not copy: ${(j:, :)failed}"
}

pyenv_command() {
  [[ -x $PYENV_ROOT/bin/pyenv ]] || fail "pyenv was not found in $PYENV_ROOT."
  "$PYENV_ROOT/bin/pyenv" "$@"
}

install_python() {
  local version release
  for version in "$@"; do
    release=$(pyenv_command latest -k "$version") ||
      fail "This pyenv doesn't know Python $version. Update pyenv, then try again."
    pyenv_command install -s "$release"
    print -r -- "Python $release is installed. Run 'pyenv local $release' in a project to select it, or 'pyenv global $release' to use it everywhere."
  done
}

uninstall_python() {
  local version newest
  for version in "$@"; do
    pyenv_command uninstall -f "$version"
    if [[ $(pyenv_command global) == "$version" ]]; then
      newest=$(pyenv_command versions --bare | sed -n '/^3\.[0-9]*\.[0-9]*$/p' | sort -V | sed -n '$p')
      pyenv_command global "${newest:-system}"
      print -r -- "The global Python is now ${newest:-the system's own}."
    fi
  done
}

install_windows_app() {
  local -a app
  app=(--id "$1" --exact --source winget)
  if [[ -n $2 ]]; then
    # --force also allows going back to an older version.
    winget_install install $app --version "$2" --force
  elif winget.exe list $app </dev/null >/dev/null 2>&1; then
    winget_install upgrade $app --include-unknown
  else
    winget_install install $app
  fi
}

# Some uninstallers open a window, and winget doesn't wait for it. Exit with 75
# when the app is still there, so the menu doesn't call it uninstalled.
uninstall_windows_app() {
  local -a app
  app=(--id "$2" --exact --source winget)
  winget.exe uninstall $app
  if winget.exe list $app </dev/null >/dev/null 2>&1; then
    print -r -- "  ! $title[$1] is still installed. Finish in its own uninstall window."
    exit 75
  fi
}

install_extension() {
  command -v code >/dev/null 2>&1 ||
    fail "The code command was not found. Open a new terminal after installing VS Code, then try again."
  code --install-extension "$1${2:+@$2}" --force
}

action=$1
if [[ $action == copy-packages ]]; then
  (( $# > 3 )) || usage
  shift
  copy_packages "$@"
  exit
fi
[[ $action == (install|uninstall) && -n $2 ]] || usage
tool=$2
shift 2

case $tool in
  node|python)
    [[ $# -gt 0 && $argv[-1] == [0-9]* ]] || usage
    ${action}_$tool "$@" ;;
  vscode:?*)
    if [[ $action == install ]]; then
      install_extension "${tool#*:}" "$1"
    else
      code --uninstall-extension "${tool#*:}"
    fi ;;
  *)
    # fzf can come from Git or a package.
    if [[ -n $repositories[$tool] && ( $tool != fzf || -e $directories[fzf] ) ]]; then
      ${action}_git_tool "$tool" "$@"
      exit
    fi
    package=${package_of[$tool]#*:}
    case $package_of[$tool] in
      apt:*) ${action}_apt_tool "$tool" ;;
      brew:homebrew)
        [[ $action == install ]] || fail "Other tools need Homebrew, so it can't be uninstalled here."
        install_homebrew ;;
      brew:*) ${action}_brew_package --formula ${=package} ;;
      cask:*) ${action}_brew_package --cask "$package" ;;
      winget:*)
        if [[ $action == install ]]; then
          install_windows_app "$package" "$1"
        else
          uninstall_windows_app "$tool" "$package"
        fi ;;
      *)
        print -u2 -r -- "Unknown tool on $system_name: $tool"
        usage ;;
    esac ;;
esac
