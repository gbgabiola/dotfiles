#!/usr/bin/env zsh
# Ask about installing or updating each app in windows/winget.json, then do the
# chosen ones.
# Run it in Ubuntu on WSL.

set -e
source "${0:A:h}/prompt.zsh"
source "${0:A:h}/installers.zsh"

if ! command -v winget.exe >/dev/null 2>&1; then
  print -u2 'winget.exe was not found. Run this in WSL with App Installer on Windows.'
  exit 1
fi

package_ids() {
  sed -n 's/.*"PackageIdentifier" *: *"\([^"]*\)".*/\1/p' "$1"
}

if ! confirm 'Choose Windows apps to install or update?'; then
  exit 0
fi

print 'Checking which apps Windows already has...'
export_dir=$(mktemp -d)
trap 'rm -rf -- "$export_dir"' EXIT
# winget can't write to every WSL path, so check for the file it leaves behind.
winget.exe export --source winget --output "$(wslpath -w "$export_dir")\\apps.json" \
  </dev/null >/dev/null 2>&1 || true
if [[ ! -s $export_dir/apps.json ]]; then
  print -u2 'winget could not list the installed apps; nothing was installed.'
  exit 1
fi
installed=(${(f)"$(package_ids "$export_dir/apps.json")"})
# Each line ends with the installed and available versions.
upgrades=(${(f)"$(winget.exe upgrade --source winget </dev/null 2>/dev/null | tr '\r' '\n')"})

# available_update <id>: print the newer version, if there is one.
available_update() {
  local line
  local -a fields
  for line in $upgrades; do
    fields=(${=line})
    if (( ${fields[(Ie)$1]} )); then
      print -r -- "$fields[-1]"
      return
    fi
  done
}

chosen=()
updates=()
for app in ${(f)"$(package_ids "${0:A:h:h}/windows/winget.json")"}; do
  # This script already runs inside them.
  [[ $app == (Microsoft.WSL|Canonical.Ubuntu) ]] && continue
  if (( ${installed[(Ie)$app]} )); then
    version=$(available_update "$app")
    if [[ -z $version ]]; then
      up_to_date "$app"
    elif confirm "Update $app to $version?"; then
      updates+=("$app")
    fi
  elif confirm "Install $app?"; then
    chosen+=("$app")
  fi
done

failed=()
for app in $chosen; do
  winget_install install --id "$app" --exact --source winget || failed+=("$app")
done
for app in $updates; do
  winget_install upgrade --id "$app" --exact --source winget || failed+=("$app")
done
if (( $#failed )); then
  print -u2 -- "Failed to install or update: ${(j:, :)failed}"
  exit 1
fi
