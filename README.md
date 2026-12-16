# read-aloud: Claude Code skills that speak Claude's answers and your selected text

Type `/read-aloud` (or just say "read") in Claude Code and the previous answer is read out loud. Type `/read-selected`, or press a hotkey in any app, to hear the text you selected. Speech comes from **Kokoro-82M**, a small, natural-sounding voice model that runs entirely on your Mac. There's no cloud TTS and no API key.

Before speaking, Claude rewrites the answer for the ear: it drops markdown, links and source lists, turns tables into sentences, and spells out things voices usually mangle ("K3.1" becomes "K3 point 1", "GB" becomes "gigabytes"). Audio starts quickly because each chunk plays while the next one is generated.

## Requirements
- An Apple Silicon Mac (Kokoro runs on [MLX](https://github.com/ml-explore/mlx))
- Python 3.10, 3.11 or 3.12. Apple's built-in `python3` is often 3.9; the installer looks for a newer one and tells you if it can't find one (`brew install python@3.12` fixes that).
- About 2 GB of disk: roughly 1.5 GB of Python packages and 340 MB for the voice model
- [Claude Code](https://claude.com/claude-code)

## Install
```bash
git clone https://github.com/narinehzargarian/claude-read-aloud.git
cd claude-read-aloud
./install.sh
```
The installer:
1. copies the skill into `~/.claude/skills/read-aloud`
2. creates a Python environment in `~/.local/share/read-aloud/venv` with `mlx-audio`
3. downloads Kokoro-82M (about 340 MB) and tests every voice

If Kokoro isn't installed, or its model files were deleted (for example by a cache cleaner), the skill falls back to the built-in macOS `say` voice and tells you to re-run `install.sh`.

## Use
| You type | What happens |
|---|---|
| `/read-aloud` | Reads the previous answer in the default voice |
| `/read-aloud am_michael` | Uses a male US voice |
| `/read-aloud british 1.2` | British female voice, a bit faster |
| `/read-aloud just the bottom line` | Reads only that part |
| `stop` | Stops playback |

Voices: `af_heart` (default), `af_bella`, `am_michael`, `bf_emma`, `bm_george`. Speed: 0.5–1.5.

You can also run the speaker yourself:
```bash
~/.claude/skills/read-aloud/speak.sh notes.txt --voice bf_emma --speed 1.1
~/.claude/skills/read-aloud/speak.sh --stop     # stops only read-aloud, not your other audio
```

## Read selected text

There are two ways, and both use the same voices and the same stop.

### `/read-selected` in Claude Code (smart)
Select text in your terminal, copy it, and type `/read-selected`. Claude rewrites it for listening before speaking: it drops prompts and color codes, leads with the error in a stack trace, turns `ls -l` listings and tables into sentences, and summarizes long code. Voice and speed work like `/read-aloud` (`/read-selected british 1.2`).

> In Apple's Terminal, selecting doesn't copy, so press ⌘C first. iTerm2 and Ghostty can copy on select.
> Before Claude sees anything, a local script (`clip_check.py`) checks the clipboard for things that look like secrets: private keys, API keys and tokens (AWS, GitHub, OpenAI, Anthropic, Slack, Google, Stripe), JWTs, `password=` style lines, connection strings with passwords, and long random-looking tokens. If it finds one, it tells Claude only *that* a secret was found, never the text, and nothing is read. Otherwise the text goes to Claude to be rewritten. Pattern checks can miss things, so for sensitive text use the hotkey, which never leaves your Mac.

### Right-click menu and Control-Shift-R (built into macOS)
The installer adds a **Read Selection Aloud** Quick Action. Select text in almost any Mac app (Safari, Chrome, Notes, Mail, Pages, Preview, Terminal), right-click, and choose **Read Selection Aloud** (under **Services** if you have several Quick Actions), or press **Control-Shift-R**. macOS hands the selected text straight to it, so it needs no copying, no Accessibility permission and no third-party launcher. Press it again with text selected to stop.

Electron apps (VS Code, Slack, Discord, Notion) don't support macOS Services, and Terminal windows running a full-screen program such as Claude Code may not pass the selection on. The hotkey helper below covers those.

Change the shortcut with `python3 macos/install_quick_action.py --shortcut '^~r'` (`^` Control, `$` Shift, `~` Option, `@` Command), or remove it with `--remove`.

### Control-Shift-R everywhere (hotkey helper)
macOS Services shortcuts don't fire in Terminal (it sends Control keys to the program running in it) or in Electron apps such as VS Code, Slack and Notion. The installer therefore also starts a tiny helper, **Read Aloud Hotkey**, that owns Control-Shift-R in every app: select text, press it, and it copies the selection and reads it. Press again to stop. It starts at login, has no Dock icon, and needs Accessibility permission once (System Settings > Privacy & Security > Accessibility) so it can press Cmd-C; without it, it reads what's already on the clipboard. It needs the Swift compiler (`xcode-select --install`).

Change the keys, voice or speed with `zsh macos/install_hotkey.sh --key r --mods control,option --voice bf_emma --speed 1.2`, or remove it with `zsh macos/install_hotkey.sh --remove`. Changing keys, voice or speed keeps the Accessibility permission. Only when the helper's code changes (an update, or `--rebuild`) is the app rebuilt, and then macOS forgets the permission: remove **Read Aloud Hotkey** from the Accessibility list, press the hotkey, and allow it again. The installer tells you when. Each press is logged (never the text itself) to `~/.local/share/read-aloud/hotkey.log`.

### Other launchers (optional)
The helper above is all most people need. If you'd rather use a launcher you already have, run `~/.claude/skills/read-aloud/read-clipboard.sh --copy-selection` from it (it presses ⌘C in the front app, then reads; drop the flag to read the clipboard as is). Give it **different keys** from the helper's Control-Shift-R, or the two will clash, and allow that launcher under Accessibility so it can press ⌘C.

For [Raycast](https://raycast.com): Settings → Extensions → **Script Commands** → **Add Directories**, add `~/.local/share/read-aloud/raycast`, and record a hotkey for **Read Selection Aloud** (newer Raycast versions may ask you to sign in first). Set `READ_ALOUD_VOICE` and `READ_ALOUD_SPEED` at the top of `raycast/read-selection.sh` to change its voice and speed.

## Configuration
- `READ_ALOUD_PYTHON`: point to a different Python that already has `mlx-audio` installed.
- Once installed, the model loads with `HF_HUB_OFFLINE=1`, so it never reaches the network while speaking.

## Tests
```bash
python3 -m unittest discover -s tests -t tests
```
The tests use only the standard library. They run in a throwaway home folder with a fake clipboard, a fake audio player and a fake Kokoro model, so they make no sound, need no MLX, and never touch your clipboard or installed skill.

## Uninstall
```bash
zsh macos/install_hotkey.sh --remove
python3 macos/install_quick_action.py --remove
rm -rf ~/.claude/skills/read-aloud ~/.claude/skills/read-selected ~/.local/share/read-aloud
```

## Credits
- [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) by hexgrad (Apache-2.0), using the [MLX conversion](https://huggingface.co/mlx-community/Kokoro-82M-bf16)
- [mlx-audio](https://github.com/Blaizzy/mlx-audio) by Prince Canuma

## License
MIT
