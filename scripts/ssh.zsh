#!/usr/bin/env zsh
# Set up a personal Git identity and SSH key, then one for each organization.
# Everything is written to your home directory, never to this checkout, and
# existing keys, hosts and identities are kept.

set -e
umask 077
source "${0:A:h}/prompt.zsh"
source "${0:A:h}/platform.zsh"

if ! command -v ssh-keygen >/dev/null 2>&1; then
  print -u2 -r -- "ssh-keygen is required. $(install_hint 'sudo apt install openssh-client' 'brew install openssh')"
  exit 1
fi

ssh_dir=$HOME/.ssh

# ask <question> <pattern> [default]: put a valid answer in REPLY.
ask() {
  local question=$1 pattern=$2 default=$3
  while true; do
    print -rn -- "$question${default:+ [$default]}: "
    if ! read -r REPLY; then
      print
      print -u2 'No answer received; stopping.'
      exit 1
    fi
    REPLY=${REPLY:-$default}
    [[ $REPLY =~ $pattern ]] && return
    print 'That is not a valid answer. Try again.'
  done
}

name_pattern='^[A-Za-z0-9][A-Za-z0-9_-]*$'
owner_pattern='^[A-Za-z0-9][A-Za-z0-9._-]*$'
host_pattern='^[A-Za-z0-9][A-Za-z0-9.-]*$'
email_pattern='^[^[:space:]@]+@[^[:space:]@]+$'
path_pattern='^(~|/)[^"*?]*$'

# Names after Host in ~/.ssh/config and the files this script writes.
configured_hosts() {
  local file
  for file in "$ssh_dir/config" "$ssh_dir"/config.d/*.conf(N); do
    [[ -r $file ]] || continue
    sed -n 's/^[[:space:]]*[Hh][Oo][Ss][Tt][[:space:]=]\{1,\}//p' "$file"
  done | tr -s '[:space:]' '\n'
}

# make_key <default path> <email> <host>: put the private key's path in REPLY.
make_key() {
  local key type=(-t ed25519)
  # Azure DevOps accepts only RSA keys.
  [[ $3 == *(dev.azure.com|visualstudio.com) ]] && type=(-t rsa -b 4096)
  ask 'SSH key file; an existing key is reused' "$path_pattern" "$1"
  key=${REPLY/#\~/$HOME}
  if [[ -e $key ]]; then
    print -r -- "Using the existing key $key"
  else
    mkdir -p -- "${key:h}"
    print 'Choose a passphrase to protect the key, or press Enter twice for none.'
    ssh-keygen $type -C "$2" -f "$key"
  fi
  REPLY=$key
}

# add_host <alias> <host> <key>
add_host() {
  local config=$ssh_dir/config include='Include config.d/*.conf' existing=
  mkdir -p -- "$ssh_dir/config.d"
  print -rl -- \
    "Host $1" \
    "  HostName $2" \
    '  User git' \
    "  IdentityFile \"$3\"" \
    '  IdentitiesOnly yes' \
    '  AddKeysToAgent yes' >"$ssh_dir/config.d/$1.conf"

  # Include has to come before the first Host block to apply to every host.
  [[ -e $config ]] && existing=$(<"$config")
  if (( ! ${${(f)existing}[(Ie)$include]} )); then
    if [[ -n $existing ]]; then
      cp -p -- "$config" "$config.backup"
      print -r -- "Saved your current SSH config as $config.backup"
      print -rl -- "$include" '' "$existing" >"$config"
    else
      print -r -- "$include" >"$config"
    fi
  fi
  print -r -- "Added $1 to $ssh_dir/config.d/$1.conf"
}

# show_key <key> <alias> <host>: explain how to register the key, then test it.
show_key() {
  local page='your SSH key settings'
  case $3 in
    github.com) page=https://github.com/settings/ssh/new ;;
    gitlab.com) page=https://gitlab.com/-/user_settings/ssh_keys ;;
    bitbucket.org) page=https://bitbucket.org/account/settings/ssh-keys/ ;;
  esac
  if [[ -r $1.pub ]]; then
    print -r -- $'\n'"Add this public key to your account on $3, at $page:"$'\n'
    print -r -- "$(<"$1.pub")"$'\n'
  fi
  if confirm 'Have you added it, and want to test the connection?'; then
    # Git hosts refuse a shell, so a working login still exits with an error.
    ssh -T "git@$2" || true
  fi
}

# rewrite_urls <alias> <prefix>...: use the alias for repositories whose URL
# starts with a prefix, so normal clone URLs pick the right key.
rewrite_urls() {
  local base=$1 prefix
  shift
  for prefix in "$@"; do
    if ! git config --global --get-all "url.$base.insteadOf" 2>/dev/null | grep -Fqx -- "$prefix"; then
      git config --global --add "url.$base.insteadOf" "$prefix"
    fi
  done
}

setup_personal() {
  local email key
  print -r -- $'\n''-- Personal --'
  # Set these before adding organizations: Git uses the last value it reads, so
  # the organizations' settings must come later in ~/.gitconfig.
  if ! git config --global user.name >/dev/null; then
    ask 'Your name for commits' '[^[:space:]]'
    git config --global user.name "$REPLY"
  fi
  if ! git config --global user.email >/dev/null; then
    ask 'Your email for commits' "$email_pattern"
    git config --global user.email "$REPLY"
  fi
  email=$(git config --global user.email)
  print -r -- "Default identity: $(git config --global user.name) <$email>"

  if (( ${hosts[(Ie)github.com]} )); then
    print 'Already set up: SSH settings for github.com'
  elif confirm 'Set up an SSH key for your personal GitHub account?'; then
    make_key '~/.ssh/id_ed25519' "$email" github.com
    key=$REPLY
    add_host github.com github.com "$key"
    show_key "$key" github.com github.com
  fi
}

setup_organization() {
  local name email folder identity host owner key alias prefix
  local -a prefixes
  print -r -- $'\n''-- Organization --'
  ask 'Short name, such as acme' "$name_pattern"
  name=$REPLY
  ask 'Folder for its repositories' "$path_pattern" "~/dev/work/$name"
  folder=${${REPLY/#\~/$HOME}%/}
  identity=$folder/.gitconfig-$name

  # Git accepts ~ in both the condition and the path.
  if git config --global "includeIf.gitdir:${folder/#$HOME/~}/.path" >/dev/null ||
    git config --global "includeIf.gitdir:$folder/.path" >/dev/null; then
    print -r -- "Already set up: Git identity for $folder"
    identity=
    email=$(git config --global user.email)
  else
    ask 'Your email for its commits' "$email_pattern"
    email=$REPLY
    (umask 022 && mkdir -p -- "$folder")
    git config --file "$identity" user.email "$email"
    git config --global "includeIf.gitdir:${folder/#$HOME/~}/.path" "${identity/#$HOME/~}"
    print -r -- "Repositories in $folder now commit as $email"
  fi

  if ! confirm "Does $name need its own SSH key? Answer no if your personal account has access."; then
    return 0
  fi
  ask 'Git host' "$host_pattern" github.com
  host=${(L)REPLY}
  ask "Organization or workspace name in its $host URLs" "$owner_pattern" "$name"
  owner=$REPLY
  alias=$host-$name

  if (( ${hosts[(Ie)$alias]} )); then
    print -r -- "Already set up: SSH settings for $alias"
  else
    make_key "~/.ssh/id_$name" "$email" "$host"
    key=$REPLY
    add_host "$alias" "$host" "$key"
    hosts+=("$alias")
  fi

  # Azure DevOps puts a version before the organization in its SSH URLs.
  prefix=$owner/
  [[ $host == ssh.dev.azure.com ]] && prefix=v3/$owner/
  prefixes=("git@$host:$prefix")
  [[ $host == github.com ]] && prefixes+=("gh:$prefix")
  rewrite_urls "git@$alias:$prefix" $prefixes
  print -r -- "git@$host:$prefix... now uses the key for $name"

  if [[ -n $key ]]; then
    if [[ -n $identity ]] && confirm "Sign $name commits with this SSH key?"; then
      git config --file "$identity" gpg.format ssh
      git config --file "$identity" user.signingKey "$key.pub"
      git config --file "$identity" commit.gpgSign true
      git config --file "$identity" tag.gpgSign true
      print 'Add the public key as a signing key too, so commits show as verified.'
    fi
    show_key "$key" "$alias" "$host"
  fi
}

if ! confirm 'Set up Git identities and SSH keys?'; then
  exit 0
fi
mkdir -p -- "$ssh_dir"
hosts=(${(f)"$(configured_hosts)"})
(( $#hosts )) && print -r -- "SSH hosts already set up: ${(j:, :)hosts}"

setup_personal
while confirm 'Add an organization?'; do
  setup_organization
done
