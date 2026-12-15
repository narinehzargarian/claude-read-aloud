#!/bin/zsh
# Speak a text file with Kokoro-82M. Falls back to macOS `say` if Kokoro isn't installed.
# Usage: speak.sh <text-file> [--voice af_heart] [--speed 1.0]
here="${0:A:h}"
py="${READ_ALOUD_PYTHON:-$HOME/.local/share/read-aloud/venv/bin/python}"
if [[ -x "$py" ]]; then
  exec "$py" -I "$here/speak.py" "$@"
else
  print -u2 "read-aloud: Kokoro not installed (run install.sh); using macOS say"
  exec say -f "$1"
fi
