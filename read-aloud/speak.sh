#!/bin/zsh
# Speak a text file with Kokoro-82M. Falls back to macOS `say` if Kokoro isn't installed.
# Usage: speak.sh <text-file> [--voice af_heart] [--speed 1.0]
#        speak.sh --stop          stop the current read (and nothing else)
here="${0:A:h}"
pidfile="$HOME/.local/share/read-aloud/speak.pid"
playerfile="$HOME/.local/share/read-aloud/player.pid"

if [[ "${1:-}" == --stop ]]; then
  # Silence our own player at once (never other audio), then let speak.py clean up and exit.
  [[ -f "$playerfile" && -f "$pidfile" ]] && kill "$(<"$playerfile")" 2>/dev/null
  if [[ -f "$pidfile" ]] && kill "$(<"$pidfile")" 2>/dev/null; then
    print 'read-aloud: stopped'
  else
    print 'read-aloud: nothing is playing'
  fi
  exit 0
fi

if [[ -z "${1:-}" || ! -f "$1" ]]; then
  print -u2 'usage: speak.sh <text-file> [--voice af_heart] [--speed 1.0]   |   speak.sh --stop'
  exit 2
fi

py="${READ_ALOUD_PYTHON:-$HOME/.local/share/read-aloud/venv/bin/python}"
if [[ ! -x "$py" ]]; then
  py="$(command -v python3)"   # speak.py itself falls back to `say` when Kokoro is missing
fi
if [[ -z "$py" ]]; then
  print -u2 'read-aloud: no Python found; using the macOS say voice instead'
  exec say -f "$1"
fi
exec "$py" -I "$here/speak.py" "$@"
