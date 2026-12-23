#!/usr/bin/env zsh
# Go through the optional tools, asking whether to install or update each one.

scripts_dir=${0:A:h}
failed=()

# Keep going when a step fails, so one bad download doesn't block the rest.
step() {
  local title=$1 script=$2
  print -r -- $'\n'"== $title =="
  zsh "$scripts_dir/$script" || failed+=("$title: zsh scripts/$script")
}

print 'Answer y to install or update a tool, or press Enter to skip it.'

step 'Command-line tools' apt.zsh
step 'Zsh' zsh.zsh
step 'Node.js' nodejs.zsh
step 'Python' python.zsh
if command -v winget.exe >/dev/null 2>&1; then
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
