# Keep Zsh configuration in ~/.config/zsh. Zsh reads this file only while
# ZDOTDIR is unset; systems that set ZDOTDIR in /etc/zsh/zshenv skip it.
export ZDOTDIR="$HOME/.config/zsh"
[[ -r "$ZDOTDIR/.zshenv" ]] && source "$ZDOTDIR/.zshenv"
