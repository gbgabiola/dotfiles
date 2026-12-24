# Finds out which system this is. The setup scripts source this file and use:
#
#   os               macos, linux or other
#   wsl              1 inside Windows Subsystem for Linux, otherwise 0
#   system_name      a name to show, such as "Ubuntu 24.04 LTS on WSL"
#   package_manager  apt, brew, or none when the setup can't install packages

typeset -g os wsl system_name package_manager

# detect_platform [ostype] [os-release file] [kernel release file]
detect_platform() {
  local ostype=${1:-$OSTYPE} release=${2:-/etc/os-release}
  local kernel=${3:-/proc/sys/kernel/osrelease} key value
  local -A distribution
  wsl=0 package_manager=none

  case $ostype in
    darwin*)
      os=macos package_manager=brew
      system_name="macOS $(sw_vers -productVersion 2>/dev/null || true)"
      system_name=${system_name% }
      # Find Homebrew before a new shell adds it to PATH.
      for key in /usr/local /opt/homebrew; do
        if [[ -x $key/bin/brew && ":$PATH:" != *:$key/bin:* ]]; then
          path=($key/bin $path)
        fi
      done ;;
    linux*)
      os=linux
      if [[ -r $release ]]; then
        while IFS='=' read -r key value; do
          distribution[$key]=${(Q)value}
        done <"$release"
      fi
      system_name=${distribution[PRETTY_NAME]:-Linux}
      # Mint, Pop!_OS and others name the system they are based on in ID_LIKE.
      if [[ " ${distribution[ID]:-} ${distribution[ID_LIKE]:-} " == *' '(debian|ubuntu)' '* ]]; then
        package_manager=apt
      fi
      if [[ -r $kernel && ${(L)"$(<"$kernel")"} == *microsoft* ]]; then
        wsl=1 system_name+=' on WSL'
      fi ;;
    *) os=other system_name=$ostype ;;
  esac
}

# install_hint <apt command> <macOS command>: say how to get a missing program.
install_hint() {
  case $package_manager in
    apt) print -r -- "Install it with: $1" ;;
    brew) print -r -- "Install it with: $2" ;;
    *) print -r -- "Install it with your system's package manager." ;;
  esac
}

detect_platform
