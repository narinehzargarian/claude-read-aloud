#!/bin/zsh

# Required parameters:
# @raycast.schemaVersion 1
# @raycast.title Read Selection Aloud
# @raycast.mode silent

# Optional parameters:
# @raycast.icon 🔊
# @raycast.packageName Read Aloud
# @raycast.description Read the selected text aloud with the local Kokoro voice. Press again to stop.

# Set READ_ALOUD_VOICE (af_heart, af_bella, am_michael, bf_emma, bm_george) or READ_ALOUD_SPEED here to change the default.
export READ_ALOUD_VOICE="${READ_ALOUD_VOICE:-af_heart}"
export READ_ALOUD_SPEED="${READ_ALOUD_SPEED:-1.0}"
exec "$HOME/.claude/skills/read-aloud/read-clipboard.sh" --copy-selection
