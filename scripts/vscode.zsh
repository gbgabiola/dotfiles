#!/usr/bin/env zsh

set -e

e='\033'
RESET="${e}[0m"
BOLD="${e}[1m"
CYAN="${e}[0;96m"
RED="${e}[0;91m"
YELLOW="${e}[0;93m"
GREEN="${e}[0;92m"

# Success reporter
info() {
  echo -e "${CYAN}${*}${RESET}"
}

ask() {
  printf "${YELLOW}${*} [y/N]: ${RESET}"
}

# Error reporter
error() {
  echo -e "${RED}${*}${RESET}"
}

# Success reporter
success() {
  echo -e "${GREEN}${*}${RESET}"
}

# End section
finish() {
  success "Done!"
  echo
}

link_to() {
  local extension=$1
  echo "https://marketplace.visualstudio.com/items?itemName=$extension"
}

on_start() {
  info '                                 __     '
  info '  _   __ _____ _____ ____   ____/ /___  '
  info ' | | / // ___// ___// __ \ / __  // _ \ '
  info ' | |/ /(__  )/ /__ / /_/ // /_/ //  __/ '
  info ' |___//____/ \___/ \____/ \__,_/ \___/  '
  info '                                        '
  info "This script will guide you through setting up VSCode."
  echo "It will not install anything without your direct agreement!"
  echo
  ask "Do you want to proceed with installation?" && read -r answer
  echo
  if [[ $answer != [yY] ]]; then
    exit 0
  fi
}

check_code() {
  info "Checking if VSCode is installed in PATH..."

  if ! command -v code >/dev/null 2>&1; then
    error "VSCode command is not installed in PATH!"
    echo
    echo "Please, perform following actions:"
    echo "  1) Open VSCode"
    echo "  2) Open Command Palette (View->Command Palette)"
    echo "  3) Run 'Install code command in PATH'"
    echo "  4) Run this script again"
    echo
    exit 1
  fi

  # Extension IDs are case-insensitive, so compare them in lowercase.
  installed=(${(L)${(f)"$(code --list-extensions 2>/dev/null)"}})

  finish
}

code_install() {
  local extension=$1

  if (( ${installed[(Ie)${(L)extension}]} )); then
    success "$extension is already installed."
    return
  fi

  info "We are going to install $extension."
  echo "Link: $(link_to $extension)"
  ask "Do you agree to install $extension?" && read -r answer
  if [[ $answer != [yY] ]]; then
    success "Skipping..."
    echo
    return
  fi

  if code --install-extension "$extension"; then
    :
  else
    local exit_status=$?
    print -u2 -- "Failed to install $extension (exit $exit_status)."
    exit "$exit_status"
  fi

  finish
}

# VS Code can't list pending updates, so ask once for all of them.
code_update() {
  (( $#installed )) || return 0
  ask "Do you want to update the extensions that were already installed?" && read -r answer
  if [[ $answer == [yY] ]]; then
    code --update-extensions
  fi
}

on_finish() {
  echo
  success "VSCode successfully configured!"
  echo
}

main() {
  # Start
  on_start
  # Check 'code' in PATH
  check_code

  # Extensions that act on files run where the files are, so install them
  # into VS Code's WSL server. Settings Sync restores the Windows side.
  code_install dbaeumer.vscode-eslint
  code_install esbenp.prettier-vscode
  code_install eamodio.gitlens
  code_install christian-kohler.npm-intellisense
  code_install christian-kohler.path-intellisense
  code_install ms-vscode.vscode-typescript-next
  code_install yzhang.markdown-all-in-one
  code_install ritwickdey.liveserver
  code_install formulahendry.code-runner
  code_install wakatime.vscode-wakatime

  code_update

  # Finish
  on_finish
}

main "$*"
