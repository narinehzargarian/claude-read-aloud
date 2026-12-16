#!/bin/zsh
# Read the clipboard (or the current selection) aloud, entirely on this Mac. Made for a global hotkey.
#
#   read-clipboard.sh                   read what's on the clipboard
#   read-clipboard.sh --copy-selection  press Cmd-C in the front app first, then read (select text, press hotkey)
#   read-clipboard.sh --stdin           read text given on stdin (used by the macOS Quick Action, which
#                                       receives the selection directly: no Cmd-C, no Accessibility needed)
#
# Pressing it while something is being read stops the reading instead (toggle).
# Voice and speed come from READ_ALOUD_VOICE / READ_ALOUD_SPEED (defaults: af_heart, 1.0).

# Launchers such as Raycast often start scripts without a UTF-8 locale, which garbles pbpaste output.
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8
here="${0:A:h}"
state="$HOME/.local/share/read-aloud"
pidfile="$state/speak.pid"

notify() { osascript -e "display notification \"$1\" with title \"Read Aloud\"" >/dev/null 2>&1 }
# One line per press in ~/.local/share/read-aloud/hotkey.log, to diagnose hotkey setups (trimmed to the last 200 lines).
trace() {
  mkdir -p "$state"; print -r -- "$(date '+%F %T') $*" >> "$state/hotkey.log"
  # Trim only past 400 lines, through a per-process temp file, so near-simultaneous presses rarely collide.
  if (( $(wc -l < "$state/hotkey.log") > 400 )); then
    tail -n 200 "$state/hotkey.log" > "$state/hotkey.log.$$" 2>/dev/null && mv "$state/hotkey.log.$$" "$state/hotkey.log"
  fi
}
trace "pressed args=${*:-none} launcher=${READ_ALOUD_LAUNCHER:-${TERM_PROGRAM:-$(ps -o comm= -p $PPID 2>/dev/null | xargs basename 2>/dev/null)}}"

# Toggle: a second press stops the current reading. Only if the PID really is our reader:
# a stale PID file (after a crash or SIGKILL) may name a reused PID that belongs to another app.
if [[ -f "$pidfile" ]]; then
  pid="$(<"$pidfile")"
  if [[ "$pid" == <-> ]] && ps -p "$pid" -o command= 2>/dev/null | grep -q 'read-aloud/speak\.py'; then
    trace "toggle: stopping the current read"
    exec "$here/speak.sh" --stop
  fi
  rm -f "$pidfile" "$state/player.pid"
fi

if [[ "${1:-}" == --stdin ]]; then
  input="$(cat)"                              # the text macOS handed over (the toggle above already ran)
fi

if [[ "${1:-}" == --copy-selection ]]; then
  # Needs Accessibility permission for the app running this (e.g. Raycast). Without it, read the clipboard as is.
  before="$(pbpaste 2>/dev/null | shasum)"
  # Wait (up to 1.5 s) until the hotkey's modifiers are released, then press Cmd-C. Sending it while the
  # user still holds Option/Shift/Ctrl would deliver a different shortcut, such as Option-Cmd-C.
  if osascript -l JavaScript >/dev/null 2>&1 <<'JXA'
ObjC.import('AppKit');
const held = 0x20000 | 0x40000 | 0x80000 | 0x100000;   // shift, control, option, command
for (let i = 0; i < 75 && ($.NSEvent.modifierFlags & held); i++) delay(0.02);
Application('System Events').keystroke('c', {using: 'command down'});
JXA
  then
    for _ in {1..10}; do                      # wait up to 0.5 s for the copy to land
      sleep 0.05
      [[ "$(pbpaste 2>/dev/null | shasum)" != "$before" ]] && break
    done
    [[ "$(pbpaste 2>/dev/null | shasum)" != "$before" ]] && trace "copied the selection" || trace "Cmd-C sent but clipboard unchanged (nothing selected, or the app ignored it)"
  else
    trace "could not press Cmd-C (no Accessibility permission?)"
    notify 'Allow Accessibility access to copy the selection. Reading the clipboard instead.'
  fi
fi

mkdir -p "$state"
f="$(mktemp "${TMPDIR:-/tmp}/read-aloud-clip.XXXXXX")"
py="${READ_ALOUD_PYTHON:-$state/venv/bin/python}"
[[ -x "$py" ]] || py="$(command -v python3)"
if [[ "${1:-}" == --stdin ]]; then
  print -rn -- "$input" | "$py" -I "$here/clean.py" > "$f"
else
  pbpaste 2>/dev/null | "$py" -I "$here/clean.py" > "$f"
fi

if [[ ! -s "$f" ]]; then
  rm -f "$f"
  if [[ "${1:-}" == --stdin ]]; then
    trace "nothing to read (no text selected)"
    notify 'Nothing to read: no text is selected.'
  else
    trace "nothing to read (clipboard empty or not text)"
    notify 'Nothing to read: the clipboard is empty or is not text.'
  fi
  exit 0
fi

trace "reading $(wc -c < "$f" | tr -d ' ') characters"
# Detach so a hotkey launcher (Raycast) can return immediately; the temp file is removed when speech ends.
# The whole subshell's stdin/stdout/stderr are redirected too: if it kept the launcher's pipes open,
# the launcher would wait for the reading to finish.
( "$here/speak.sh" "$f" --voice "${READ_ALOUD_VOICE:-af_heart}" --speed "${READ_ALOUD_SPEED:-1.0}"; rm -f "$f" ) \
    </dev/null >>"$state/last.log" 2>&1 &!
exit 0
