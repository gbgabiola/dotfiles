# Installers shared by the setup scripts, which source this file.

typeset -ga ids
typeset -gA group title about needs package_of

# read_tools <package manager> <wsl>: read the tools this system can have from
# tools.tsv. package_of says where each one comes from, such as apt:fd-find,
# brew:fd, cask:iterm2 or winget:Git.Git. Tools without a package there are left
# out, except those that install the same way on every system.
installers_dir=${0:A:h}
read_tools() {
  local line step id package
  local -a fields
  ids=() group=() title=() about=() needs=() package_of=()
  for line in "${(@)${(f)"$(<"$installers_dir/tools.tsv")"}[2,-1]}"; do
    fields=("${(@ps:\t:)line}")
    fields=("${(@)fields/#%-/}")
    step=$fields[1] id=$fields[2] package=
    case $1 in
      apt) package=${fields[6]:+apt:$fields[6]} ;;
      brew) [[ $fields[7] == *:* ]] && package=$fields[7] || package=${fields[7]:+brew:$fields[7]} ;;
    esac
    if [[ $step == Apps && $2 == 1 ]]; then
      step=Windows package=${fields[8]:+winget:$fields[8]}
    fi
    [[ $step == (Tools|Apps|Windows) && -z $package ]] && continue
    ids+=("$id")
    group[$id]=$step title[$id]=$fields[3] about[$id]=$fields[4] needs[$id]=$fields[5]
    package_of[$id]=$package
  done
}

# winget_install <install|upgrade> <option>...: run winget. WSL passes on only the
# last byte of its exit codes.
# https://github.com/microsoft/winget-cli/blob/master/doc/windows/package-manager/winget/returnCodes.md
winget_install() {
  local code=0
  winget.exe "$@" || code=$?
  case $code in
    43) return 0 ;; # 0x8A15002B: there is no newer version.
    9) print 'Restart Windows to finish.' ;; # 0x8A150109
    *) return $code ;;
  esac
}

# install_nvm <tag>: install nvm into NVM_DIR without editing shell files.
install_nvm() {
  local installer=$(mktemp)
  trap 'rm -f -- "$installer"' EXIT
  curl -fsSL -o "$installer" "https://raw.githubusercontent.com/nvm-sh/nvm/$1/install.sh" || return
  mkdir -p -- "$NVM_DIR"
  PROFILE=/dev/null bash "$installer"
}

# https://github.com/cli/cli/blob/trunk/docs/install_linux.md#debian
install_github_cli() {
  local keyring=/etc/apt/keyrings/githubcli-archive-keyring.gpg
  local download=$(mktemp)
  trap 'rm -f -- "$download"' EXIT
  wget -nv -O "$download" https://cli.github.com/packages/githubcli-archive-keyring.gpg || return
  sudo install -D -m 644 -- "$download" "$keyring" || return
  print -r -- "deb [arch=$(dpkg --print-architecture) signed-by=$keyring] https://cli.github.com/packages stable main" |
    sudo tee /etc/apt/sources.list.d/github-cli.list >/dev/null || return
  sudo apt-get update && sudo apt-get install -y gh
}

# https://docs.brew.sh/Installation. It explains what it does and asks first.
install_homebrew() {
  local installer=$(mktemp)
  trap 'rm -f -- "$installer"' EXIT
  curl -fsSL -o "$installer" https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh || return
  /bin/bash "$installer"
}
