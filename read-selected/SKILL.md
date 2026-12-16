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

1. **Check the clipboard locally first, without looking at it.** Never run `pbpaste` yourself: that would send the clipboard to the model before checking it for secrets. Instead run:
   ```bash
   d="${CLAUDE_JOB_DIR:-$HOME/.claude}/tmp"; mkdir -p "$d"; f="$d/read-selected-$(date +%s)-$RANDOM.txt"
   python3 -I "$HOME/.claude/skills/read-aloud/clip_check.py" "$f"
   ```
   It prints one line and nothing from the clipboard:
   - `empty`: tell the user "Nothing to read. Select the text and press Cmd-C, then run /read-selected again." Stop. (In Apple's Terminal, selecting doesn't copy; iTerm2 and Ghostty can copy on select.)
   - `secret kinds=...`: tell the user in one line that the clipboard looks like it contains a secret (name the kinds), so you didn't read it, and that the local hotkey can read it without sending it anywhere. Stop. Never try to view the clipboard another way.
   - `ok chars=N lines=N file=PATH`: if N chars is over about 20,000, ask whether to read all of it or just a part. Otherwise read PATH with the **Read tool**, then delete it later along with the spoken file.

2. **Rewrite it as plain spoken text**, the way the `read-aloud` skill does, plus these terminal-specific rules:
   - Drop shell prompts (`$`, `%`, `❯`, `user@host:~$`), color codes, box-drawing characters and progress bars.
   - Command plus output: say what was run in a few words ("You ran git status. It says…"), then the meaningful output.
   - Logs and stack traces: lead with the error message and where it happened; skip repeated frames and timestamps.
   - Tables and `ls -l` style listings: turn them into sentences; for long lists give the count and the first few items.
   - Code: describe briefly ("a 30-line Python function called load config") unless the user asked to hear the code itself.
   - Keep the meaning and order. Don't add your own commentary unless the user asked.

3. **Save it and speak it.** Never put the spoken text inside a shell command or heredoc: copied terminal text often contains lines like `EOF`, which would end a heredoc early and run the rest as commands.
   - Get a fresh path: `echo "${CLAUDE_JOB_DIR:-$HOME/.claude}/tmp/read-selected-speech-$(date +%s)-$RANDOM.txt"`
   - Write the spoken text to that exact path with the **Write tool** (not Bash).
   - Speak it in the background (`run_in_background: true`), removing both temp files afterwards:
     ```bash
     "$HOME/.claude/skills/read-aloud/speak.sh" "<speech path>" --voice af_heart --speed 1.0; rm -f "<speech path>" "<clipboard path from step 1>"
     ```

4. **Tell the user** in one short line that it's playing and that they can say "stop".

5. **When the background command finishes**, if its output has a line starting with `read-aloud:`, pass that on in one line (for example "re-run install.sh"). Otherwise say nothing more.

## Stopping
If the user says "stop", run `"$HOME/.claude/skills/read-aloud/speak.sh" --stop`. It stops only read-aloud's playback.

## Faster, without Claude
For instant reading anywhere (any app, not just the terminal), the user can bind `read-clipboard.sh --copy-selection` to a hotkey; see the README. That path cleans text locally with simple rules instead of rewriting it.
