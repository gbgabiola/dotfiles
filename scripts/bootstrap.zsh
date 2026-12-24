#!/usr/bin/env zsh
# Set up the optional tools. In a terminal, show a menu to install, update,
# switch or uninstall each one; otherwise ask about them one by one.

scripts_dir=${0:A:h}
failed=()

# --- Plain questions ---------------------------------------------------------

# Keep going when a step fails, so one bad download doesn't block the rest.
step() {
  local title=$1 script=$2
  print -r -- $'\n'"== $title =="
  zsh "$scripts_dir/$script" || failed+=("$title: zsh scripts/$script")
}

ask_step_by_step() {
  print 'Answer y to install or update a tool, or press Enter to skip it.'
  case $package_manager in
    apt) step 'Command-line tools' apt.zsh ;;
    brew) print 'Homebrew tools and apps need the menu, so run this in a terminal for those.' ;;
    *) print -r -- "This setup can't install packages on $system_name, so it leaves those tools out." ;;
  esac
  step 'Zsh' zsh.zsh
  step 'Node.js' nodejs.zsh
  step 'Python' python.zsh
  if (( wsl )) && command -v winget.exe >/dev/null 2>&1; then
    step 'Windows apps' windows.zsh
  fi
  step 'VS Code extensions' vscode.zsh
  step 'Git identities and SSH keys' ssh.zsh

  print
  if (( $#failed )); then
    print -u2 'These steps did not finish. Rerun them on their own:'
    print -u2 -rl -- "  "$^failed
    exit 1
  fi
  print 'Setup finished. Open a new Zsh session to use the new tools.'
}

# --- Menu --------------------------------------------------------------------

# tool_name <id>: add the prefix tool.zsh expects.
tool_name() {
  case $group[$1] in
    Extensions) REPLY="vscode:$1" ;;
    *) REPLY=$1 ;;
  esac
}

install_choice() {
  local version
  local -a arguments source_packages
  case $1 in
    ssh) zsh "$scripts_dir/ssh.zsh" ;;
    npm-globals)
      source_packages=(${=target[$1]})
      for version in ${=target[node]}; do
        zsh "$scripts_dir/tool.zsh" copy-packages $source_packages[1] $version ${source_packages[2,-1]} || return
      done ;;
    *)
      [[ -n $new_default[$1] ]] && arguments=(--default)
      arguments+=(${${=target[$1]}:#latest})
      tool_name $1
      zsh "$scripts_dir/tool.zsh" install $REPLY $arguments ;;
  esac
}

uninstall_choice() {
  local -a list
  list=(${=removes[$1]})
  if [[ $removes[$1] == all ]]; then
    list=()
    [[ -n $many[$1] ]] && list=(${=installed[$1]})
  fi
  tool_name $1
  zsh "$scripts_dir/tool.zsh" uninstall $REPLY $list
}

# blocked_by <install|uninstall> <id>: set REPLY to a failure that makes this
# choice pointless or unsafe.
blocked_by() {
  local need
  REPLY=
  if [[ $1 == install ]]; then
    for need in ${=needs[$2]} ${${(M)2:#npm-globals}:+node}; do
      (( ${broken[(Ie)$need]} )) && REPLY=$title[$need] && break
    done
  else
    # Keep the old version when the new one, or its packages, didn't arrive.
    for need in $2 ${${(M)2:#node}:+npm-globals}; do
      (( ${broken[(Ie)$need]} )) && REPLY=$title[$need] && break
    done
  fi
  [[ -n $REPLY ]]
}

run_choices() {
  local entry action id name color count=0 done_word
  local -a work skipped broken last
  for id in $ids; do
    [[ -n $target[$id] ]] || continue
    # Updating the terminal can close it, so leave it for the end.
    if [[ $id == windows-terminal ]]; then last+=("install $id"); else work+=("install $id"); fi
  done
  # Remove what is installed inside a tool before the tool.
  for id in ${(Oa)ids}; do
    [[ -n $removes[$id] ]] && work+=("uninstall $id")
  done
  work+=($last)
  (( $#work )) || return 1

  # Installing from outdated package lists can fail.
  for id in $ids; do
    [[ $id == fzf && -e $HOME/.fzf ]] && continue
    if [[ $package_of[$id] == apt:* && -n $target[$id] ]]; then
      print -r -- $'\n'"  ${B}Refreshing apt's package lists$R"
      sudo apt-get update || true
      break
    fi
  done

  for entry in $work; do
    action=${entry%% *} id=${entry#* }
    name=$title[$id] color=$CYAN
    [[ $action == uninstall ]] && name="Uninstall $name" color=$RED
    print -r -- $'\n'"  $B${color}[$(( ++count ))/$#work] $name$R"
    if blocked_by $action $id; then
      skipped+=("$name, because $REPLY failed")
      [[ $action == install ]] && broken+=($id)
      print -r -- "  $YELLOW– Skipped, because $REPLY failed$R"
    elif ${action}_choice $id; then
      done_word='is ready'
      [[ $id == npm-globals ]] && done_word='are copied'
      [[ $action == uninstall ]] && done_word='is uninstalled'
      print -r -- "  $GREEN✓ $title[$id] $done_word$R"
    elif (( $? != 75 )); then # tool.zsh explains what is left to do.
      broken+=($id)
      failed+=("$name")
      print -r -- "  $RED✗ $name failed$R"
    fi
  done

  print
  if (( $#failed )); then
    print -u2 -r -- "  $B$RED$#failed failed:$R ${(j:, :)failed}"
    (( $#skipped )) && print -u2 -rl -- "  ${YELLOW}Skipped:$R "$^skipped
    print -u2 '  The output above shows why. Run this again to retry.'
    exit 1
  fi
  print -r -- "  $B$GREEN$#work finished.$R Open a new Zsh session to use the changes."
}

source "$scripts_dir/platform.zsh"
if [[ ! -t 0 || ! -t 1 || $TERM == dumb ]] || ! command -v python3 >/dev/null 2>&1; then
  ask_step_by_step
  exit
fi

# The menu draws characters that need UTF-8.
[[ ${(L)${LC_ALL:-${LC_CTYPE:-$LANG}}} == *utf(-|)8* ]] || export LC_ALL=C.UTF-8
source "$scripts_dir/installers.zsh"
source "$scripts_dir/menu.zsh"
if ! choose_tools || ! run_choices; then
  print 'Nothing was changed.'
fi
