# Shell configuration shortcuts
alias zconfig='vim ${ZDOTDIR}/.zshrc'
alias zalias='vim ${ZDOTDIR}/aliases.zsh'
alias zdir='cd ${ZDOTDIR}'
alias zcustom='cd ${ZSH_CUSTOM}'
# Update the dotfiles from any directory
alias dotup='zsh "$DOTFILES/scripts/update.zsh"'

# Directories (win is a function in functions.zsh)
alias dev='cd ~/dev'
alias hub='cd ~/dev/github'
alias sandbox='cd ~/dev/sandbox'
alias open='explorer.exe'
alias ...='cd ../../'
alias ....='cd ../../../'

# Listing
alias cls='clear'
alias l='ls'
alias l.='ls -a'
alias ll='ls -lh'
alias ll.='ls -lAh'

# Ubuntu installs fd as fdfind.
if ! command -v fd >/dev/null && command -v fdfind >/dev/null; then
  alias fd='fdfind'
fi
