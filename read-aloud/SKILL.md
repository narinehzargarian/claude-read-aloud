---
name: read-aloud
description: Reads Claude's previous message out loud through the speakers using the local Kokoro-82M voice model. Use when the user says "read it aloud", "read that out loud", "read", "say it", "speak your answer", or invokes /read-aloud. Optional args - a voice (af_heart, af_bella, am_michael, bf_emma, bm_george) and/or a speed like 1.2.
---

# Read Aloud

Speak your **previous message** (the last reply you gave before this request) with the local Kokoro voice model.

## Arguments
`$ARGUMENTS` may contain:
- a voice: `af_heart` (default, US female), `af_bella` (US female), `am_michael` (US male), `bf_emma` (UK female), `bm_george` (UK male). Also accept plain words: "male" → `am_michael`, "british" → `bf_emma`, "british male" → `bm_george`.
- a speed between 0.5 and 1.5 (default 1.0). "faster" → 1.2, "slower" → 0.85.
- anything else (e.g. "the table only", "just the bottom line") narrows what part of the previous message to read.

## Steps

1. **Take your previous reply** from the conversation. Use only your own words, never tool output, and never this request itself.

2. **Rewrite it as plain spoken text** so it sounds natural when read:
   - Drop markdown symbols (`#`, `*`, `|`, backticks), links and URLs, and any "Sources:" list.
   - Turn tables into sentences ("On DeepSWE, model A scores 74 and model B scores 78").
   - Spell out things a voice would mangle: "3.1" in a name → "3 point 1", "~" → "about", "→" → "to", "GB" → "gigabytes", file paths → describe them briefly ("your Documents folder").
   - Skip code blocks; say "there's a code example on screen" instead.
   - Keep the meaning and order; don't add or summarize content unless the user asked.

3. **Write it to a temp file**, then speak it in the background so you can keep responding:
   ```bash
   f="${CLAUDE_JOB_DIR:-$HOME/.claude}/tmp/read-aloud.txt"; mkdir -p "$(dirname "$f")"
   cat > "$f" <<'EOF'
   <spoken text>
   EOF
   "$HOME/.claude/skills/read-aloud/speak.sh" "$f" --voice af_heart --speed 1.0
   ```
   Run that command with `run_in_background: true`. If Kokoro isn't installed, the script falls back to the macOS `say` voice on its own.

4. **Tell the user** in one short line that it's playing, and that they can say "stop" to end it.

## Stopping
If the user says "stop", run: `pkill -f read-aloud/speak.py; killall afplay 2>/dev/null; killall say 2>/dev/null`
