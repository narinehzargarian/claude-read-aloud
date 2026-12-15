#!/bin/zsh
# Read the clipboard (or the current selection) aloud, entirely on this Mac. Made for a global hotkey.
#
#   read-clipboard.sh                   read what's on the clipboard
#   read-clipboard.sh --copy-selection  press Cmd-C in the front app first, then read (select text, press hotkey)
#
# Pressing it while something is being read stops the reading instead (toggle).
# Voice and speed come from READ_ALOUD_VOICE / READ_ALOUD_SPEED (defaults: af_heart, 1.0).
here="${0:A:h}"
state="$HOME/.local/share/read-aloud"
pidfile="$state/speak.pid"

notify() { osascript -e "display notification \"$1\" with title \"Read Aloud\"" >/dev/null 2>&1 }

# Toggle: a second press stops the current reading.
if [[ -f "$pidfile" ]] && kill -0 "$(<"$pidfile")" 2>/dev/null; then
  exec "$here/speak.sh" --stop
fi

if [[ "${1:-}" == --copy-selection ]]; then
  # Needs Accessibility permission for the app running this (e.g. Raycast). Without it, read the clipboard as is.
  before="$(pbpaste 2>/dev/null | shasum)"
  if osascript -e 'tell application "System Events" to keystroke "c" using command down' >/dev/null 2>&1; then
    for _ in {1..10}; do                      # wait up to 0.5 s for the copy to land
      sleep 0.05
      [[ "$(pbpaste 2>/dev/null | shasum)" != "$before" ]] && break
    done
  else
    notify 'Allow Accessibility access to copy the selection. Reading the clipboard instead.'
  fi
fi

mkdir -p "$state"
f="$(mktemp "${TMPDIR:-/tmp}/read-aloud-clip.XXXXXX")"
py="${READ_ALOUD_PYTHON:-$state/venv/bin/python}"
[[ -x "$py" ]] || py="$(command -v python3)"
pbpaste 2>/dev/null | "$py" -I "$here/clean.py" > "$f"

if [[ ! -s "$f" ]]; then
  rm -f "$f"
  notify 'Nothing to read: the clipboard is empty or is not text.'
  exit 0
fi

# Detach so a hotkey launcher (Raycast) can return immediately; the temp file is removed when speech ends.
( "$here/speak.sh" "$f" --voice "${READ_ALOUD_VOICE:-af_heart}" --speed "${READ_ALOUD_SPEED:-1.0}" \
    >>"$state/last.log" 2>&1; rm -f "$f" ) &!
exit 0
