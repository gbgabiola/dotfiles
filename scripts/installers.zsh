# Installers shared by the setup scripts, which source this file.

# https://github.com/pyenv/pyenv/wiki#suggested-build-environment
python_libraries=(
  make build-essential libssl-dev zlib1g-dev libbz2-dev libreadline-dev
  libsqlite3-dev curl git libncursesw5-dev xz-utils tk-dev libxml2-dev
  libxmlsec1-dev libffi-dev liblzma-dev libzstd-dev
)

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
