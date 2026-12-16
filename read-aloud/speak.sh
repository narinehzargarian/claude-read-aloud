#!/bin/zsh
# Speak a text file with Kokoro-82M. Falls back to macOS `say` if Kokoro isn't installed.
# Usage: speak.sh <text-file> [--voice af_heart] [--speed 1.0]
#        speak.sh --stop          stop the current read (and nothing else)
here="${0:A:h}"
pidfile="$HOME/.local/share/read-aloud/speak.pid"
playerfile="$HOME/.local/share/read-aloud/player.pid"

# A PID file can outlive its process (crash, SIGKILL) and the PID can be reused by another app,
# so only signal a PID whose command really is ours.
is_ours() { [[ "$1" == <-> ]] && ps -p "$1" -o command= 2>/dev/null | grep -qE "$2" }

if [[ "${1:-}" == --stop ]]; then
  # Signal speak.py first (it is usually waiting on the player, so it wakes, stops the player and
  # cleans up at once), then silence our own player directly in case speak.py is mid-generation.
  # Never touches other audio.
  [[ -f "$playerfile" ]] && player="$(<"$playerfile")"
  [[ -f "$pidfile" ]] && reader="$(<"$pidfile")"
  if is_ours "${reader:-}" 'read-aloud/speak\.py' && kill "$reader" 2>/dev/null; then
    is_ours "${player:-}" '^(afplay|say) ' && kill "$player" 2>/dev/null
    for _ in {1..40}; do [[ -f "$pidfile" ]] || break; sleep 0.05; done   # wait up to 2 s for cleanup
    print 'read-aloud: stopped'
  else
    rm -f "$pidfile" "$playerfile"          # clear stale state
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
