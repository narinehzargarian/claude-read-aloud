# read-aloud: a Claude Code skill that speaks Claude's last answer

Type `/read-aloud` (or just say "read") in Claude Code and the previous answer is read out loud by **Kokoro-82M**, a small, natural-sounding voice model that runs entirely on your Mac. There's no cloud TTS and no API key.

Before speaking, Claude rewrites the answer for the ear: it drops markdown, links and source lists, turns tables into sentences, and spells out things voices usually mangle ("K3.1" becomes "K3 point 1", "GB" becomes "gigabytes"). Audio starts quickly because each chunk plays while the next one is generated.

## Requirements
- An Apple Silicon Mac (Kokoro runs on [MLX](https://github.com/ml-explore/mlx))
- Python 3.10–3.12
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
3. downloads Kokoro-82M (about 330 MB) and tests every voice

If Kokoro isn't installed, the skill falls back to the built-in macOS `say` voice, so it still works.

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
```

## Configuration
- `READ_ALOUD_PYTHON`: point to a different Python that already has `mlx-audio` installed.
- Once installed, the model loads with `HF_HUB_OFFLINE=1`, so it never reaches the network while speaking.

## Uninstall
```bash
rm -rf ~/.claude/skills/read-aloud ~/.local/share/read-aloud
```

## Credits
- [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) by hexgrad (Apache-2.0), using the [MLX conversion](https://huggingface.co/mlx-community/Kokoro-82M-bf16)
- [mlx-audio](https://github.com/Blaizzy/mlx-audio) by Prince Canuma

## License
MIT
