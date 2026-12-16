#!/bin/zsh
# Build and start the global hotkey helper (works in every app, Terminal included), and start it at login.
#
#   install_hotkey.sh                                   Control-Shift-R, default voice and speed
#   install_hotkey.sh --key r --mods control,option     other keys
#   install_hotkey.sh --voice bf_emma --speed 1.2       other voice / speed
#   install_hotkey.sh --remove
set -euo pipefail

here="${0:A:h}"
label="local.read-aloud.hotkey"
app="$HOME/.local/share/read-aloud/Read Aloud Hotkey.app"
agent="$HOME/Library/LaunchAgents/$label.plist"
key=r mods=control,shift voice=af_heart speed=1.0
usage='usage: install_hotkey.sh [--key r] [--mods control,shift] [--voice af_heart] [--speed 1.0] | --remove'

loaded() { launchctl print "gui/$UID/$label" >/dev/null 2>&1 }
stop_agent() {
  launchctl bootout "gui/$UID/$label" 2>/dev/null || true
  for _ in {1..40}; do loaded || return 0; sleep 0.05; done   # wait up to 2 s until it is really gone
}

if [[ "${1:-}" == --remove ]]; then
  stop_agent
  rm -rf "$app" "$agent"
  print 'Removed the Read Aloud hotkey helper. You can also remove "Read Aloud Hotkey" from'
  print 'System Settings > Privacy & Security > Accessibility.'
  exit 0
fi
while (( $# )); do
  case "$1" in
    --key|--mods|--voice|--speed) (( $# >= 2 )) || { print -u2 "$usage"; exit 2 }; typeset "${1#--}=$2"; shift 2 ;;
    *) print -u2 "$usage"; exit 2 ;;
  esac
done

# Check everything before installing: a bad value would otherwise install a helper that cannot start.
key="${key:l}" mods="${mods:l}"
[[ "$key" == [a-z] ]] || { print -u2 "install_hotkey.sh: --key must be one letter, a to z (got '$key')"; exit 2 }
for m in ${(s:,:)mods}; do
  [[ "$m" == (control|shift|option|command) ]] || { print -u2 "install_hotkey.sh: --mods takes control, shift, option and command, comma separated (got '$mods')"; exit 2 }
done
[[ -n "${(s:,:)mods}" ]] || { print -u2 'install_hotkey.sh: --mods needs at least one modifier'; exit 2 }
[[ "$voice" == (af_heart|af_bella|am_michael|bf_emma|bm_george) ]] || { print -u2 "install_hotkey.sh: unknown voice '$voice' (af_heart, af_bella, am_michael, bf_emma, bm_george)"; exit 2 }
[[ "$speed" == <->(|.<->) ]] && (( speed >= 0.5 && speed <= 1.5 )) || { print -u2 "install_hotkey.sh: --speed must be between 0.5 and 1.5 (got '$speed')"; exit 2 }

if ! command -v swiftc >/dev/null; then
  print -u2 'Skipping the hotkey helper: the Swift compiler is missing. Install it with: xcode-select --install'
  exit 1
fi

stop_agent
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "${agent:h}"
swiftc -O -o "$app/Contents/MacOS/read-aloud-hotkey" "$here/hotkey/main.swift"
cat > "$app/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleIdentifier</key><string>$label</string>
  <key>CFBundleName</key><string>Read Aloud Hotkey</string>
  <key>CFBundleExecutable</key><string>read-aloud-hotkey</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSUIElement</key><true/>
</dict></plist>
EOF
codesign --force --sign - --identifier "$label" "$app" >/dev/null 2>&1

cat > "$agent" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key><array>
    <string>$app/Contents/MacOS/read-aloud-hotkey</string>
    <string>--key</string><string>$key</string>
    <string>--mods</string><string>$mods</string>
  </array>
  <key>EnvironmentVariables</key><dict>
    <key>READ_ALOUD_VOICE</key><string>$voice</string>
    <key>READ_ALOUD_SPEED</key><string>$speed</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>ThrottleInterval</key><integer>30</integer>
  <key>ProcessType</key><string>Interactive</string>
</dict></plist>
EOF
# launchd can briefly refuse a label it is still tearing down ("Bootstrap failed: 5"): retry once.
launchctl bootstrap "gui/$UID" "$agent" 2>/dev/null || { sleep 1; launchctl bootstrap "gui/$UID" "$agent" }

sleep 1
if ! launchctl print "gui/$UID/$label" 2>/dev/null | grep -q 'state = running'; then
  print -u2 "The hotkey helper did not stay running: another app probably already uses $mods + $key."
  print -u2 'Pick other keys with --key and --mods.'
  exit 1
fi
print "Started the Read Aloud hotkey ($mods + $key, voice $voice, speed $speed). It starts again at every login."
print 'Accessibility: every install builds a new copy of the app, so macOS asks again (or the old entry stops'
print 'working). In System Settings > Privacy & Security > Accessibility, remove "Read Aloud Hotkey", then press'
print 'the hotkey and allow it. Without it, the hotkey reads whatever is already on the clipboard.'
