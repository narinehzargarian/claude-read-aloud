---
name: read-selected
description: Reads the text the user selected and copied (the clipboard) out loud with the local Kokoro-82M voice, after rewriting it to sound natural. Use when the user says "read the selected text", "read what I copied", "read my selection", "read the clipboard", or invokes /read-selected. Optional args - a voice (af_heart, af_bella, am_michael, bf_emma, bm_george) and/or a speed like 1.2.
---

# Read Selected

Speak the text the user selected and copied, using the same speaker as the `read-aloud` skill.

## Arguments
`$ARGUMENTS` may contain a voice, a speed, or a narrowing instruction, exactly as in the `read-aloud` skill:
- voices: `af_heart` (default), `af_bella`, `am_michael` ("male"), `bf_emma` ("british"), `bm_george` ("british male")
- speed 0.5–1.5 (default 1.0); "faster" → 1.2, "slower" → 0.85
- anything else ("just the error", "only the summary") narrows what to read

## Steps

1. **Get the selection** with `pbpaste`. (In Apple's Terminal, selecting text doesn't copy it; the user must press Cmd-C first. iTerm2 and Ghostty can copy on select.)
   - If it's empty or not text, tell the user: "Nothing to read. Select the text and press Cmd-C, then run /read-selected again." Stop.
   - If it looks like a secret (API keys, tokens, passwords, private keys), don't read or repeat it. Tell the user why in one line and stop.
   - If it's over about 20,000 characters, ask whether to read all of it or just a part before continuing.

2. **Rewrite it as plain spoken text**, the way the `read-aloud` skill does, plus these terminal-specific rules:
   - Drop shell prompts (`$`, `%`, `❯`, `user@host:~$`), color codes, box-drawing characters and progress bars.
   - Command plus output: say what was run in a few words ("You ran git status. It says…"), then the meaningful output.
   - Logs and stack traces: lead with the error message and where it happened; skip repeated frames and timestamps.
   - Tables and `ls -l` style listings: turn them into sentences; for long lists give the count and the first few items.
   - Code: describe briefly ("a 30-line Python function called load config") unless the user asked to hear the code itself.
   - Keep the meaning and order. Don't add your own commentary unless the user asked.

3. **Write it to a temp file and speak it in the background** (`run_in_background: true`):
   ```bash
   d="${CLAUDE_JOB_DIR:-$HOME/.claude}/tmp"; mkdir -p "$d"
   f="$(mktemp "$d/read-selected.XXXXXX")"
   cat > "$f" <<'EOF'
   <spoken text>
   EOF
   "$HOME/.claude/skills/read-aloud/speak.sh" "$f" --voice af_heart --speed 1.0; rm -f "$f"
   ```

4. **Tell the user** in one short line that it's playing and that they can say "stop".

5. **When the background command finishes**, if its output has a line starting with `read-aloud:`, pass that on in one line (for example "re-run install.sh"). Otherwise say nothing more.

## Stopping
If the user says "stop", run `"$HOME/.claude/skills/read-aloud/speak.sh" --stop`. It stops only read-aloud's playback.

## Faster, without Claude
For instant reading anywhere (any app, not just the terminal), the user can bind `read-clipboard.sh --copy-selection` to a hotkey; see the README. That path cleans text locally with simple rules instead of rewriting it.
