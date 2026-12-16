#!/bin/zsh
# Build and start the global hotkey helper (works in every app, Terminal included), and start it at login.
#
#   install_hotkey.sh                          Control-Shift-R
#   install_hotkey.sh --key r --mods control,option
#   install_hotkey.sh --remove
set -euo pipefail

here="${0:A:h}"
label="local.read-aloud.hotkey"
app="$HOME/.local/share/read-aloud/Read Aloud Hotkey.app"
agent="$HOME/Library/LaunchAgents/$label.plist"
key=r mods=control,shift

stop_agent() { launchctl bootout "gui/$UID/$label" 2>/dev/null || true }

if [[ "${1:-}" == --remove ]]; then
  stop_agent
  rm -rf "$app" "$agent"
  print 'Removed the Read Aloud hotkey helper. You can also remove "Read Aloud Hotkey" from'
  print 'System Settings > Privacy & Security > Accessibility.'
  exit 0
fi
while (( $# )); do
  case "$1" in
    --key) key="$2"; shift 2 ;;
    --mods) mods="$2"; shift 2 ;;
    *) print -u2 "usage: install_hotkey.sh [--key r] [--mods control,shift] | --remove"; exit 2 ;;
  esac
done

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
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>ThrottleInterval</key><integer>30</integer>
  <key>ProcessType</key><string>Interactive</string>
</dict></plist>
EOF
launchctl bootstrap "gui/$UID" "$agent"

print "Started the Read Aloud hotkey ($mods + $key). It starts again at every login."
print 'The first time, macOS asks to allow "Read Aloud Hotkey" under Accessibility; turn it on so it can copy'
print 'the selection. Without it, the hotkey reads whatever is already on the clipboard.'
