# The setup menu, which bootstrap.zsh sources. choose_tools shows it and fills:
#
#   target    what to install per tool: "latest" or versions; for npm-globals
#             the source Node.js version and its packages
#   removes   what to uninstall per tool: "all" or versions
#   new_default[node]  set when the new version becomes the default
#
# It installs nothing itself. detect.py finds the installed versions.

typeset -ga ids steps items choices marked sources reply
typeset -gA group title about needs inside many fixed
typeset -gA installed state latest versions globals target removes new_default

R=$'\e[0m' B=$'\e[1m' D=$'\e[2m'
RED=$'\e[91m' GREEN=$'\e[92m' YELLOW=$'\e[93m' BLUE=$'\e[94m' MAGENTA=$'\e[95m' CYAN=$'\e[96m'

# --- Tools -------------------------------------------------------------------

# item <step> <id> <name> <description>
item() {
  ids+=("$2")
  group[$2]=$1 title[$2]=$3 about[$2]=$4
}

item Tools build-essential build-essential 'Compilers that npm packages with native code need'
item Tools curl curl 'Downloads files; the nvm installer uses it'
item Tools fd fd 'Fast file finder behind the s and s/ directory jumpers'
item Tools fzf fzf 'Fuzzy finder for picking files, folders and history'
item Tools gh 'GitHub CLI' 'Pull requests, issues and releases from the terminal'
item Tools build-libraries 'Python build libraries' 'Headers pyenv needs to build a complete Python'
item Zsh oh-my-zsh oh-my-zsh 'Framework that loads the prompt, plugins and completion'
item Zsh powerlevel10k Powerlevel10k 'Fast prompt with Git status; needs a Nerd Font'
item Zsh zsh-autosuggestions zsh-autosuggestions 'Suggests commands from your history as you type'
item Zsh zsh-syntax-highlighting zsh-syntax-highlighting 'Colors commands as you type, and marks mistakes in red'
item Languages nvm nvm 'Installs Node.js versions and switches between them'
item Languages node Node.js 'JavaScript runtime; each version installs next to the others'
item Languages npm-globals 'Global npm packages' ''
item Languages pyenv pyenv 'Installs Python versions and picks one per project'
item Languages python Python 'Builds from source, several minutes per version'
item Windows Microsoft.WindowsTerminal 'Windows Terminal' 'Terminal with tabs for Ubuntu, PowerShell and Git Bash'
item Windows Git.Git 'Git for Windows' 'Git on the Windows side, with Git Bash'
item Windows Microsoft.VisualStudioCode 'VS Code' 'Code editor that connects to this Ubuntu'
item Windows SublimeHQ.SublimeText.4 'Sublime Text' 'Quick text editor'
item Windows Google.Chrome Chrome 'Web browser'
item Windows Postman.Postman Postman 'Sends and tests API requests'
item Windows 7zip.7zip 7-Zip 'Opens and creates archives'
item Windows IrfanSkiljan.IrfanView IrfanView 'Fast image viewer'
item Windows Spotify.Spotify Spotify 'Music'
item Windows VideoLAN.VLC VLC 'Plays almost any video or audio file'
item Extensions dbaeumer.vscode-eslint ESLint 'Shows JavaScript and TypeScript problems as you type'
item Extensions esbenp.prettier-vscode Prettier 'Formats code on save'
item Extensions eamodio.gitlens GitLens 'Shows who changed each line, and when'
item Extensions christian-kohler.npm-intellisense 'npm IntelliSense' 'Completes npm package names in imports'
item Extensions christian-kohler.path-intellisense 'Path IntelliSense' 'Completes file paths'
item Extensions ms-vscode.vscode-typescript-next 'TypeScript Nightly' 'Next TypeScript version for the editor'
item Extensions yzhang.markdown-all-in-one 'Markdown All in One' 'Shortcuts, table of contents and lists for Markdown'
item Extensions ritwickdey.liveserver 'Live Server' 'Reloads the page in the browser when you save'
item Extensions formulahendry.code-runner 'Code Runner' 'Runs the current file with one key'
item Extensions wakatime.vscode-wakatime WakaTime 'Tracks your coding time per project'
item Accounts ssh 'Git identities and SSH keys' 'Email and SSH key for your personal account and each organization'

needs[nvm]=curl
needs[node]=nvm
needs[python]='pyenv build-libraries'
needs[powerlevel10k]=oh-my-zsh
needs[zsh-autosuggestions]=oh-my-zsh
needs[zsh-syntax-highlighting]=oh-my-zsh

# Uninstalling one of these also removes what is installed inside it.
inside[oh-my-zsh]='powerlevel10k zsh-autosuggestions zsh-syntax-highlighting'
inside[nvm]=node
inside[pyenv]=python

# Tools with several versions side by side, and what can be typed for them.
many[node]='^[0-9]+(\.[0-9]+){0,2}$'
many[python]='^3\.[0-9]+(\.[0-9]+)?$'

# Tools that can't be uninstalled here, and why.
for id in build-essential curl build-libraries; do
  fixed[$id]="Ubuntu and other tools use it, so it can't be uninstalled here."
done
fixed[Microsoft.WindowsTerminal]='You may be using it right now, so uninstall it from Windows Settings.'

ids_in() {
  local id
  reply=()
  for id in $ids; do
    [[ $group[$id] == $1 ]] && reply+=($id)
  done
}

# --- Detection ---------------------------------------------------------------

# detect_tools: run detect.py and read what it finds.
detect_tools() {
  local data file line id version tick=0 detector
  local -a fields found spinner apps extensions
  spinner=(⠋ ⠙ ⠹ ⠸ ⠼ ⠴ ⠦ ⠧ ⠇ ⠏)
  ids_in Windows; apps=($reply)
  ids_in Extensions; extensions=($reply)

  data=$(mktemp -d)
  python3 "$scripts_dir/detect.py" "$data" --libraries "$python_libraries" \
    --apps "$apps" --extensions "$extensions" 2>"$data/errors" &
  detector=$!
  trap 'kill $detector 2>/dev/null; print -n "\e[?25h"; rm -rf -- "$data"; exit 130' INT TERM
  print -n $'\e[?25l'
  while kill -0 $detector 2>/dev/null; do
    found=("$data"/*.tsv(N))
    print -rn -- $'\r'"  $CYAN$spinner[$(( tick++ % 10 + 1 ))]$R Checking installed versions and updates  $D$#found of 16$R"$'\e[K'
    sleep 0.1
  done
  print -n $'\r\e[K\e[?25h'
  trap - INT TERM

  [[ -s $data/errors ]] && print -u2 -r -- "$(<"$data/errors")"
  for file in "$data"/*.tsv(N); do
    while IFS= read -r line; do
      fields=("${(@ps:\t:)line}")
      id=$fields[1]
      installed[$id]=$fields[2] state[$id]=$fields[3] latest[$id]=$fields[4] versions[$id]=$fields[5]
    done <"$file"
  done
  rm -rf -- "$data"

  # Global npm packages of each Node.js version, the default version first.
  for line in ${(s:;:)installed[npm-globals]}; do
    globals[${line%%\|*}]=${line#*\|}
  done
  for version in ${=installed[node]}; do
    [[ -n $globals[$version] ]] && sources+=($version)
  done
  installed[npm-globals]=
  state[ssh]=setup

  # An editor installed another way still runs the extensions.
  if [[ -n $installed[Microsoft.VisualStudioCode] ]]; then
    for id in $extensions; do needs[$id]=Microsoft.VisualStudioCode; done
  fi

  # Leave out what this machine doesn't have, such as Windows apps.
  found=()
  for id in $ids; do
    [[ -n $state[$id] ]] && found+=($id)
  done
  ids=($found)
  steps=()
  for id in $ids; do
    (( ${steps[(Ie)$group[$id]]} )) || steps+=($group[$id])
  done
  steps+=(Review)
}

# --- Choices -----------------------------------------------------------------

chosen() {
  [[ -n $target[$1] || -n $removes[$1] ]]
}

# Set REPLY to the tool that $1 is installed inside, if any.
owner() {
  local id
  REPLY=
  for id in ${(k)inside}; do
    (( ${${=inside[$id]}[(Ie)$1]} )) && REPLY=$id
  done
}

# removed_with_owner <id>: is the tool it lives in being uninstalled?
removed_with_owner() {
  owner $1
  [[ -n $REPLY && $removes[$REPLY] == all ]] || return 1
  message="$title[$REPLY] is being uninstalled, which removes this too."
}

# Set reply to what $1 still needs: neither installed nor selected.
missing_needs() {
  local need
  reply=()
  [[ $1 == npm-globals && -z $target[node] ]] && reply=(node)
  for need in ${=needs[$1]}; do
    [[ -n $target[$need] || ( -n $installed[$need] && -z $removes[$need] ) ]] || reply+=($need)
  done
}

names() {
  local id
  REPLY=
  for id in "$@"; do
    REPLY+="${REPLY:+ and }$title[$id]"
  done
}

plural() { # <count> <word>
  REPLY="$1 $2"
  (( $1 == 1 )) || REPLY+=s
}

# locked <id>: explain what to select first, if anything.
locked() {
  missing_needs $1
  (( $#reply )) || return 1
  names $reply
  message="Select $REPLY first"
  [[ $group[$reply[1]] != $group[$1] ]] && message+=", in the $group[$reply[1]] step"
  message+=.
}

# After a change, drop choices that lost something they need.
settle() {
  local id again=1
  local -a dropped
  while (( again )); do
    again=0
    for id in $ids; do
      [[ -n $target[$id] ]] || continue
      missing_needs $id
      if (( $#reply )); then
        target[$id]= new_default[$id]= again=1
        dropped+=($id)
      fi
    done
  done
  if (( $#dropped == 1 )); then
    message="Also deselected $title[$dropped[1]], which needs it."
  elif (( $#dropped )); then
    message="Also deselected $#dropped tools that need it."
  fi
}

clear_choice() {
  local id
  [[ -n $removes[$1] ]] && removed_with_owner $1 && return
  if [[ $removes[$1] == all ]]; then
    for id in ${=inside[$1]}; do removes[$id]=; done
  fi
  target[$1]= removes[$1]= new_default[$1]=
  settle
}

set_target() { # <id> <latest, or versions>
  [[ -n $many[$1] ]] || removes[$1]=
  target[$1]=$2 new_default[$1]=
}

# Move to the latest version. For Node.js that also changes the default, as a
# new version would otherwise go unused.
choose_latest() {
  if [[ -n $many[$1] && -z $latest[$1] ]] || [[ $state[$1] == unknown && -z $latest[$1] ]]; then
    message="Could not check $title[$1] for the latest version."
    return
  fi
  locked $1 && return
  if [[ -n $many[$1] ]]; then set_target $1 $latest[$1]; else set_target $1 latest; fi
  [[ $1 == node && -n $installed[node] ]] && new_default[node]=1
  carry_hint $1
}

set_remove() { # <id> <all, or versions>
  local id
  local -a also
  removes[$1]=$2
  if [[ $2 == all ]]; then
    target[$1]= new_default[$1]=
    for id in ${=inside[$1]}; do
      target[$id]= new_default[$id]=
      if [[ -n $installed[$id] ]]; then
        removes[$id]=all
        also+=($id)
      fi
    done
  fi
  settle
  if (( $#also == 1 )); then
    plural ${(w)#installed[$also[1]]} version
    message="This also removes $title[$also[1]]: $REPLY."
  elif (( $#also )); then
    message="This also removes the $#also tools installed inside it."
  fi
}

carry_hint() {
  [[ $1 == node && -n $target[node] && -z $target[npm-globals] ]] && (( $#sources )) || return 0
  plural ${(w)#globals[$sources[1]]} 'global npm package'
  message="$sources[1] has $REPLY; select below to carry over."
}

toggle() {
  if chosen $1; then
    clear_choice $1
  elif [[ $1 == npm-globals ]]; then
    target[$1]="$sources[1] $globals[$sources[1]]"
  elif [[ $state[$1] == setup ]]; then
    target[$1]=setup
  elif [[ $state[$1] == ok ]]; then
    message='Already the latest. Press o for more options.'
  else
    choose_latest $1
  fi
}

# --- Drawing -----------------------------------------------------------------

banner() {
  print -r -- "  $CYAN╔╦╗╔═╗╔╦╗╔═╗╦╦  ╔═╗╔═╗$R"
  print -r -- "  $BLUE ║║║ ║ ║ ╠╣ ║║  ║╣ ╚═╗$R   ${B}Set up this machine$R"
  print -r -- "  $MAGENTA═╩╝╚═╝ ╩ ╚  ╩╩═╝╚═╝╚═╝$R"
}

chip() { # <colors> <label>
  REPLY=$'\e['"$1"$'m '"${(r:9:)2}$R"
}

# Set REPLY to the installed-version column.
installed_column() {
  local -a list
  if [[ -n $many[$1] ]]; then
    list=(${=installed[$1]})
    REPLY=$list[1]
    (( $#list > 1 )) && REPLY+=" +$(( $#list - 1 ))"
  else
    REPLY=${installed[$1]/#%yes/version unknown}
  fi
  (( $#REPLY > 16 )) && REPLY="${REPLY[1,15]}…"
  [[ $group[$1] == Accounts || $1 == npm-globals ]] || REPLY=${REPLY:--}
  REPLY=${(r:17:)REPLY}
}

install_label() {
  local shown=${target[$1]// /, }
  local -a packages
  if [[ $1 == npm-globals ]]; then
    packages=(${=target[$1]})
    plural $(( $#packages - 1 )) package
    shown="$REPLY from $packages[1]"
    chip '30;102' copy
  elif [[ $target[$1] == setup ]]; then
    shown=
    chip '30;105' 'set up'
  elif [[ $target[$1] == latest ]]; then
    shown=$latest[$1]
    if [[ -n $installed[$1] ]]; then chip '30;103' update; else chip '30;106' install; fi
  elif [[ -n $new_default[$1] ]]; then
    shown+=', new default'
    chip '30;103' update
  elif [[ -n $installed[$1] && -z $many[$1] ]]; then
    chip '30;104' switch
  else
    chip '30;106' install
  fi
  REPLY+=" $shown"
}

remove_label() {
  local shown=${removes[$1]// /, }
  if [[ $shown == all ]]; then
    shown=
    if [[ -n $many[$1] ]]; then
      shown=${installed[$1]// /, }
      (( ${(w)#installed[$1]} > 3 )) && shown="all ${(w)#installed[$1]} versions"
    fi
  fi
  chip '97;41' uninstall
  REPLY+=" $shown"
}

# Set REPLY to the status column of a tool that isn't selected.
status_label() {
  missing_needs $1
  if [[ $state[$1] == ok ]]; then
    REPLY="$GREEN✓$R ${D}latest$R"
  elif (( $#reply )); then
    names $reply
    REPLY="${D}needs $REPLY$R"
  elif [[ $1 == npm-globals ]]; then
    REPLY="${D}carry over to the new version$R"
  else
    case $state[$1] in
      update) REPLY="$YELLOW↑ $latest[$1]$R" ;;
      unknown) REPLY="$D${latest[$1]:+$latest[$1] available}$R" ;;
      setup) REPLY="${D}asks questions$R" ;;
      new)
        REPLY="${D}not installed${latest[$1]:+, $latest[$1]}$R"
        [[ $1 == build-libraries ]] && REPLY="$YELLOW$latest[$1]$R" ;;
    esac
  fi
}

# Set items to the tools in the current step.
load_step() {
  local id
  items=()
  for id in $ids; do
    if [[ $steps[step] == Review ]]; then
      chosen $id && items+=($id)
    elif [[ $id == npm-globals ]]; then
      [[ $steps[step] == Languages && -n $target[node] ]] && (( $#sources )) && items+=($id)
    elif [[ $group[$id] == $steps[step] ]]; then
      items+=($id)
    fi
  done
}

# The draw functions add to lines and rows, which belong to draw.
# add_rows <row>: show the part of rows that fits around this one.
add_rows() {
  local room=$(( LINES - $#lines - 6 )) from hidden
  (( room < 3 )) && room=3
  from=$(( $1 > room ? $1 - room + 1 : 1 ))
  lines+=("${(@)rows[from,from+room-1]}")
  hidden=$(( $#rows - from - room + 1 ))
  (( hidden > 0 )) && lines+=("    $D↓ $hidden more$R")
}

draw_picker() {
  local k=0 row name note mark text
  case $mode in
    options)
      text=${installed[$current]/#%yes/version unknown}
      [[ -n $many[$current] ]] && text=${text// /, }
      lines+=("  $B$title[$current]$R  $D${text:+installed: $text}$R" '') ;;
    versions) lines+=("  ${B}Choose ${${many[$current]:+versions}:-a version} of $title[$current]$R" '') ;;
    packages) lines+=("  ${B}Carry over packages from Node.js $source$R" '') ;;
    remove) lines+=("  $B${RED}Uninstall versions of $title[$current]$R" '') ;;
  esac
  for row in "${choices[@]}"; do
    (( ++k ))
    name=${row%%\|*} note=${row#*\|}
    if [[ $mode == options ]]; then
      mark= text=${(r:24:)name}
    else
      mark="$D○$R " text=$name
      [[ -n $note ]] && text=${(r:18:)name}
      if (( ${marked[(Ie)$name]} )); then
        if [[ $mode == remove ]]; then
          mark="$RED✗$R " text="$RED$text$R"
        else
          mark="$GREEN◉$R " text="$GREEN$text$R"
        fi
      fi
    fi
    if (( k == at )); then
      rows+=("  $B$CYAN❯$R $mark$B$text$R $note")
    else
      rows+=("    $mark$text $D$note$R")
    fi
  done
  if [[ $mode == versions ]]; then
    text="${D}Another version...$R"
    [[ -n $typing ]] && text="Type a version: $B$typed$R$CYAN▏$R"
    if (( at > $#choices )); then rows+=("  $B$CYAN❯$R   $text"); else rows+=("      $text"); fi
  fi
  add_rows $at
  lines+=('' "  ${message:+$YELLOW! $message$R}" '')
  if [[ -n $typing ]]; then
    lines+=("  ${D}enter$R add   ${D}esc$R cancel")
  elif [[ $mode == options ]]; then
    lines+=("  ${D}enter$R choose   ${D}esc$R back")
  else
    lines+=("  ${D}space$R select   ${D}enter$R done   ${D}esc$R back")
  fi
}

draw_review() {
  local id
  local -a added removed
  for id in $items; do
    [[ -n $target[$id] ]] && added+=($id)
    [[ -n $removes[$id] ]] && removed+=($id)
  done
  if (( ! $#items )); then
    lines+=("  ${B}Nothing selected.$R" "  ${D}Go back to choose something, or press enter to leave.$R"
      '' "  $D←$R back   ${D}enter$R leave   ${D}q$R quit")
    return
  fi
  if (( $#added )); then
    rows+=("  ${B}Install or update, in this order$R")
    for id in $added; do
      install_label $id
      rows+=("    $GREEN•$R ${(r:28:)title[$id]} $REPLY")
    done
  fi
  if (( $#removed )); then
    (( $#added )) && rows+=('')
    rows+=("  $B${RED}Uninstall$R")
    for id in $removed; do
      remove_label $id
      rows+=("    $RED✗$R ${(r:28:)title[$id]} $REPLY")
    done
  fi
  add_rows $at
  if (( $#removed )); then
    lines+=('' "  $YELLOW! Uninstalling can't be undone.$R" ''
      "  $D←$R back   $B${RED}y$R ${B}start$R   ${D}q$R quit")
  else
    lines+=('' "  $D←$R back   ${D}enter$R ${B}start$R   ${D}q$R quit")
  fi
}

draw_step() {
  local id k mark name text label count=0
  for id in $ids; do chosen $id && (( ++count )); done
  lines+=("      $D${(r:28:):-Tool} ${(r:17:):-Installed} Status$R")
  for (( k = 1; k <= $#items; k++ )); do
    id=$items[k] name=$title[$id]
    [[ $id == npm-globals ]] && name="└ $name"
    name=${(r:28:)name}
    installed_column $id
    text=$REPLY
    if chosen $id; then
      label= mark="$RED✗$R"
      if [[ -n $target[$id] ]]; then
        install_label $id
        label="$REPLY " mark="$GREEN◉$R" name="$GREEN$name$R"
      else
        name="$RED$name$R"
      fi
      if [[ -n $removes[$id] ]]; then
        remove_label $id
        label+=$REPLY
      fi
    else
      status_label $id
      label=$REPLY mark="$D○$R"
      if [[ $state[$id] == ok ]]; then mark=' '; elif (( $#reply )); then mark="$D·$R"; fi
    fi
    if (( k == cursor )); then
      rows+=("  $B$CYAN❯$R $mark $B$name$R $text $label")
    else
      rows+=("    $mark $name $D$text$R $label")
    fi
  done
  add_rows $cursor

  if [[ -n $message ]]; then
    lines+=('' "  $YELLOW! $message$R")
  else
    text=$about[$items[cursor]]
    if [[ $items[cursor] == npm-globals ]]; then
      text=${target[npm-globals]:-"$sources[1] $globals[$sources[1]]"}
      text=${${text#* }// /, }
    fi
    lines+=('' "  $MAGENTA│$R $text")
  fi
  text="$B$GREEN$count selected$R"
  if (( COLUMNS < 84 )); then
    lines+=('' "  $text  ${D}space$R select  $B${CYAN}o$R options  ${D}enter$R next  ${D}q$R quit")
  else
    lines+=('' "  $text    $D←$R back   ${D}space$R select   $B${CYAN}o$R options   ${D}a$R all   ${D}enter$R next   ${D}q$R quit")
  fi
}

draw() {
  local -a lines rows bar
  local k out line
  for (( k = 1; k <= $#steps; k++ )); do
    if (( k < step )); then
      bar+=("$GREEN✓ $steps[k]$R")
    elif (( k == step )); then
      bar+=("$B$CYAN● $steps[k]$R")
    else
      bar+=("$D○ $steps[k]$R")
    fi
  done
  (( LINES >= 28 )) && lines+=('' ${(f)"$(banner)"})
  if (( COLUMNS < 84 )); then
    lines+=('' "  $B$CYAN$steps[step]$R $D step $step of $#steps$R" '')
  else
    lines+=('' "  ${(j:  :)bar}" '')
  fi
  if [[ -n $mode ]]; then
    draw_picker
  elif [[ $steps[step] == Review ]]; then
    draw_review
  else
    draw_step
  fi
  # Redraw in place, clearing the rest of each line, to avoid flicker.
  out=$'\e[H'
  for line in "${lines[@]}"; do
    out+="$line"$'\e[K\n'
  done
  print -rn -- "${out%$'\n'}"$'\e[J'
}

# --- Keys --------------------------------------------------------------------

read_key() {
  local rest
  if ! read -sk1 key; then
    leave_screen
    exit 1
  fi
  # Arrow keys arrive as an escape followed by two more characters.
  if [[ $key == $'\e' ]]; then
    read -t 0.05 -sk2 rest
    key+=$rest
  fi
  case $key in
    $'\e[A'|$'\eOA'|k) key=up ;;
    $'\e[B'|$'\eOB'|j) key=down ;;
    $'\e[C'|$'\eOC'|l) key=right ;;
    $'\e[D'|$'\eOD'|h) key=left ;;
    $'\n'|$'\r') key=enter ;;
    $'\x7f'|$'\b') key=backspace ;;
    $'\e') key=escape ;;
    ' ') key=space ;;
  esac
}

# move <count>: change at with the up and down keys, wrapping around.
move() {
  case $key in
    up) at=$(( at > 1 ? at - 1 : $1 )) ;;
    down) at=$(( at < $1 ? at + 1 : 1 )) ;;
    *) return 1 ;;
  esac
}

# --- Pickers -----------------------------------------------------------------

load_versions() {
  local version note old
  choices=()
  if [[ -z $versions[$current] && $group[$current] == Windows ]]; then
    message='Loading versions...'
    draw
    message=
    versions[$current]=${(j: :)${(f)"$(winget.exe show --id "$current" --exact --source winget --versions \
      </dev/null 2>/dev/null | tr -d '\r' | sed -n '/^[0-9]/p' | sed -n '1,12p')"}}
  fi
  for version in ${=versions[$current]}; do
    note=
    [[ $version == *=LTS ]] && note=LTS
    [[ $version == *=EOL ]] && note='no longer supported'
    version=${version%%=*}
    [[ $version == $latest[$current] ]] && note="newest${note:+ $note}"
    if (( ${${=installed[$current]}[(Ie)$version]} )); then
      note+="${note:+, }installed"
    elif [[ $current == python ]]; then
      for old in ${=installed[python]}; do
        [[ ${old%.*} == ${version%.*} ]] && note+="${note:+, }updates your $old"
      done
    fi
    choices+=("$version|$note")
  done
  # Versions typed earlier.
  for version in $marked; do
    (( ${choices[(I)$version\|*]} )) || choices+=("$version|")
  done
}

add_typed_version() {
  local pattern=${many[$current]:-'^[0-9][0-9A-Za-z.+-]*$'}
  if [[ ! $typed =~ $pattern ]]; then
    message="Use a version such as ${${choices[1]%%\|*}:-1.2.3}."
    return
  fi
  (( ${choices[(I)$typed\|*]} )) || choices+=("$typed|")
  [[ -n $many[$current] ]] || marked=()
  (( ${marked[(Ie)$typed]} )) || marked+=("$typed")
  at=${choices[(I)$typed\|*]} typing= typed=
}

pick_versions() {
  local at=1 key version typing= typed=
  mode=versions
  marked=(${(M)${=target[$current]}:#[0-9]*})
  load_versions
  while true; do
    draw
    read_key
    message=
    if [[ -n $typing ]]; then
      case $key in
        escape) typing= typed= ;;
        backspace) typed=${typed%?} ;;
        enter) add_typed_version ;;
        [0-9.]) typed+=$key ;;
        [A-Za-z+-]) [[ -z $many[$current] ]] && typed+=$key ;;
      esac
      continue
    fi
    move $(( $#choices + 1 )) && continue
    if (( at > $#choices )) && [[ $key == (space|enter) ]]; then
      typing=1
      continue
    fi
    case $key in
      space)
        version=${choices[at]%%\|*}
        if [[ $choices[at] == *installed* ]]; then
          message="$version is already installed."
        elif (( ${marked[(Ie)$version]} )); then
          marked=(${marked:#$version})
        elif [[ -n $many[$current] ]]; then
          marked+=($version)
        else
          marked=($version)
        fi ;;
      enter)
        if (( $#marked )); then
          set_target $current "$marked"
          carry_hint $current
        else
          target[$current]= new_default[$current]=
          settle
        fi
        return ;;
      escape|left|q) return ;;
    esac
  done
}

pick_removals() {
  local at=1 key version
  mode=remove choices=() marked=(${=removes[$current]})
  [[ $removes[$current] == all ]] && marked=(${=installed[$current]})
  for version in ${=installed[$current]}; do choices+=("$version|"); done
  choices[1]+=default
  while true; do
    draw
    read_key
    message=
    move $#choices && continue
    case $key in
      space)
        version=${choices[at]%%\|*}
        if (( ${marked[(Ie)$version]} )); then
          marked=(${marked:#$version})
        else
          marked+=($version)
          [[ $current == python ]] && message='Projects that pin this version will need another one.'
          (( at == 1 )) && message="This is your default. The newest one left replaces it."
        fi ;;
      enter) removes[$current]="$marked"; return ;;
      escape|left|q) return ;;
    esac
  done
}

pick_packages() { # <source version>
  local at=1 key name source=$1
  mode=packages choices=() marked=(${=globals[$source]})
  [[ ${target[npm-globals]%% *} == $source ]] && marked=(${=target[npm-globals]#* })
  for name in ${=globals[$source]}; do choices+=("$name|"); done
  while true; do
    draw
    read_key
    message=
    move $#choices && continue
    case $key in
      space)
        name=${choices[at]%%\|*}
        if (( ${marked[(Ie)$name]} )); then marked=(${marked:#$name}); else marked+=($name); fi ;;
      a) if (( $#marked == $#choices )); then marked=(); else marked=(${=globals[$source]}); fi ;;
      enter) target[npm-globals]=${marked:+"$source $marked"}; return ;;
      escape|left|q) return ;;
    esac
  done
}

load_options() {
  local version
  choices=()
  if [[ $current == npm-globals ]]; then
    for version in $sources; do
      plural ${(w)#globals[$version]} package
      choices+=("From Node.js $version|$REPLY")
    done
  fi
  case $state[$current] in
    new) choices+=("Install|$latest[$current]") ;;
    update|unknown)
      if [[ -n $latest[$current] ]]; then
        choices+=("${${${(M)current:#python}:+Install latest}:-Update to latest}|$latest[$current]")
      fi ;;
    setup) [[ $current == npm-globals ]] || choices+=('Set up|asks questions') ;;
  esac
  if [[ -n $versions[$current] || $group[$current] == Windows ]]; then
    choices+=("Choose ${${many[$current]:+versions}:-a version}...|")
  fi
  if [[ -z $installed[$current] ]]; then
    :
  elif [[ -n $fixed[$current] ]]; then
    message=$fixed[$current]
  elif [[ $installed[$current] == yes && $group[$current] != Windows ]]; then
    message="It was installed another way, so it can't be changed here."
  elif [[ -n $many[$current] ]]; then
    choices+=('Uninstall versions...|')
  else
    choices+=('Uninstall|')
  fi
  choices+=('Leave as it is|')
}

show_options() {
  local at=1 key choice
  current=$1
  removed_with_owner $current && return
  mode=options
  load_options
  while true; do
    draw
    read_key
    message=
    move $#choices && continue
    case $key in
      space|enter)
        choice=${choices[at]%%\|*}
        case $choice in
          Install|'Install latest'|'Update to latest')
            locked $current && continue
            choose_latest $current ;;
          'Set up') target[$current]=setup ;;
          'From Node.js '*) pick_packages ${choice##* } ;;
          Choose*)
            locked $current && continue
            pick_versions ;;
          'Uninstall versions...') pick_removals ;;
          Uninstall) set_remove $current all ;;
          *) clear_choice $current ;;
        esac
        mode=
        return ;;
      escape|left|q) mode=; return ;;
    esac
  done
}

# Select everything in the step that can be, or clear it when it already is.
# Leave out tools whose version is unknown, as they may be up to date already.
toggle_all() {
  local id
  local -a open
  for id in $items; do
    [[ $state[$id] == (ok|unknown) || -n $removes[$id] ]] && continue
    missing_needs $id
    chosen $id || (( $#reply )) || open+=($id)
  done
  if (( ! $#open )); then
    for id in $items; do target[$id]= new_default[$id]=; done
    settle
    return
  fi
  # Selecting one tool can unlock the next, so check them all in order.
  for id in $items; do
    [[ $state[$id] == (ok|unknown) || -n $removes[$id] ]] && continue
    missing_needs $id
    chosen $id || (( $#reply )) || toggle $id
  done
}

leave_screen() {
  print -n $'\e[?7h\e[?1049l\e[?25h'
}

# choose_tools: show the menu. Returns 1 when the user quits.
choose_tools() {
  local step=1 key at cursor message= mode= current=
  local -a cursors
  detect_tools
  cursors=(${steps//*/1})
  # Use the alternate screen, hide the cursor and cut long lines.
  print -n $'\e[?1049h\e[?25l\e[?7l'
  trap 'leave_screen; exit 130' INT TERM
  while true; do
    load_step
    cursor=$cursors[step]
    (( cursor > $#items )) && cursor=$(( $#items ? $#items : 1 ))
    at=$cursor
    draw
    read_key
    message=
    if [[ $steps[step] == Review ]]; then
      case $key in
        up|down) move $(( $#items + 3 )); cursors[step]=$at ;;
        left|backspace) (( step-- )) ;;
        enter) [[ -z ${(j::)removes} ]] && break ;;
        y) break ;;
        q|escape) leave_screen; trap - INT TERM; return 1 ;;
      esac
      continue
    fi
    if move $#items; then
      cursors[step]=$at
      continue
    fi
    case $key in
      left|backspace) (( step > 1 )) && (( step-- )) ;;
      right|enter) (( step++ )) ;;
      space) toggle $items[cursor] ;;
      o) show_options $items[cursor] ;;
      a) toggle_all ;;
      q|escape) leave_screen; trap - INT TERM; return 1 ;;
    esac
  done
  leave_screen
  trap - INT TERM
}
