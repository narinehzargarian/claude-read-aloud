#!/bin/zsh
# Installs the read-aloud skill for Claude Code and a local Kokoro-82M voice (Apple Silicon only).
set -euo pipefail
repo="${0:A:h}"
skill_dir="$HOME/.claude/skills/read-aloud"
venv="$HOME/.local/share/read-aloud/venv"

if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
  print 'read-aloud needs an Apple Silicon Mac (Kokoro runs on MLX).'
  exit 1
fi
# mlx-audio needs Python 3.10-3.12. Apple's /usr/bin/python3 is often 3.9, so look for a newer one first.
python=''
for cand in python3.12 python3.11 python3.10 python3; do
  p="$(command -v "$cand" 2>/dev/null)" || continue
  if "$p" -c 'import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 12) else 1)' 2>/dev/null; then
    python="$p"; break
  fi
done
if [[ -z "$python" ]]; then
  print 'read-aloud needs Python 3.10, 3.11 or 3.12, and none was found.'
  print 'Install one (for example: brew install python@3.12), then run ./install.sh again.'
  exit 1
fi
print "Using $python ($("$python" -c 'import platform; print(platform.python_version())'))"

print '1/3 Installing the skills (read-aloud, read-selected) and the hotkey script'
mkdir -p "$skill_dir" "$HOME/.claude/skills/read-selected" "${venv:h}/raycast"
cp "$repo"/read-aloud/{SKILL.md,speak.py,speak.sh,clean.py,clip_check.py,read-clipboard.sh} "$skill_dir/"
cp "$repo/read-selected/SKILL.md" "$HOME/.claude/skills/read-selected/"
cp "$repo/raycast/read-selection.sh" "${venv:h}/raycast/"
chmod +x "$skill_dir/speak.sh" "$skill_dir/read-clipboard.sh" "${venv:h}/raycast/read-selection.sh"

print '2/3 Creating the Kokoro environment (about 1.5 GB of Python packages)'
mkdir -p "${venv:h}"
"$python" -m venv "$venv"
"$venv/bin/python" -m pip install --quiet --upgrade pip
"$venv/bin/python" -m pip install --quiet 'mlx-audio==0.6.1' 'misaki[en]==0.9.4' 'soundfile==0.14.0'
"$venv/bin/python" -m spacy download en_core_web_sm >/dev/null

print '3/3 Downloading the Kokoro-82M voice model and testing it'
"$venv/bin/python" - <<'PY'
from mlx_audio.tts.utils import load_model
model = load_model('mlx-community/Kokoro-82M-bf16')
for voice in ['af_heart', 'af_bella', 'am_michael', 'bf_emma', 'bm_george']:
    list(model.generate('ready', voice=voice, lang_code='b' if voice.startswith('b') else 'a'))
PY

print 'Adding the "Read Selection Aloud" Quick Action (right-click menu, Control-Shift-R)'
python3 -I "$repo/macos/install_quick_action.py" >/dev/null

print 'Starting the global hotkey helper (Control-Shift-R in every app, Terminal and VS Code included)'
zsh "$repo/macos/install_hotkey.sh" | sed 's/^/  /' || print '  Skipped the hotkey helper; the right-click Quick Action still works.'

print 'Done.'
print '  In Claude Code: /read-aloud reads the previous answer, /read-selected reads what you copied.'
print '  Any app: select text and press Control-Shift-R (press again to stop), or right-click it and'
print '  choose "Read Selection Aloud". Allow "Read Aloud Hotkey" under System Settings > Privacy & Security'
print '  > Accessibility so the hotkey can copy the selection.'
