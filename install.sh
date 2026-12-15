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
command -v python3 >/dev/null || { print 'python3 is required (3.10-3.12).'; exit 1; }

print '1/3 Installing the skill into ~/.claude/skills/read-aloud'
mkdir -p "$skill_dir"
cp "$repo/read-aloud/SKILL.md" "$repo/read-aloud/speak.py" "$repo/read-aloud/speak.sh" "$skill_dir/"
chmod +x "$skill_dir/speak.sh"

print '2/3 Creating the Kokoro environment (this downloads a few hundred MB)'
mkdir -p "${venv:h}"
python3 -m venv "$venv"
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

print 'Done. In Claude Code, type /read-aloud (or just "read") to hear the previous answer.'
