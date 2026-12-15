"""Read a text file aloud with Kokoro-82M on Apple Silicon (MLX), falling back to macOS `say`.

Usage: speak.py <text-file> [--voice af_heart] [--speed 1.0]
Audio for chunk N+1 is generated while chunk N plays, so speech starts quickly.
"""
import argparse
import contextlib
import os
import subprocess
import sys
import tempfile

VOICES = {'af_heart', 'af_bella', 'am_michael', 'bf_emma', 'bm_george'}

ap = argparse.ArgumentParser()
ap.add_argument('file')
ap.add_argument('--voice', default='af_heart')
ap.add_argument('--speed', type=float, default=1.0)
args = ap.parse_args()

text = open(args.file, encoding='utf-8').read().strip()
if not text:
    sys.exit('nothing to read')
voice = args.voice if args.voice in VOICES else 'af_heart'
speed = max(0.5, min(1.5, args.speed))

os.environ.setdefault('HF_HUB_OFFLINE', '1')   # model is already cached; never download here
try:
    with contextlib.redirect_stdout(sys.stderr):
        from mlx_audio.tts.utils import load_model
        import numpy as np
        import soundfile as sf
        model = load_model('mlx-community/Kokoro-82M-bf16')
except Exception as e:  # Kokoro missing or broken -> built-in voice
    print(f'Kokoro unavailable ({e}); using macOS say', file=sys.stderr)
    subprocess.run(['say', '-f', args.file])
    sys.exit(0)

tmp = tempfile.mkdtemp(prefix='read-aloud-')
player = None
with contextlib.redirect_stdout(sys.stderr):
    for i, result in enumerate(model.generate(text, voice=voice, speed=speed,
                                              lang_code='b' if voice.startswith('b') else 'a')):
        wav = os.path.join(tmp, f'{i:04d}.wav')
        sf.write(wav, np.asarray(result.audio), result.sample_rate, subtype='PCM_16')
        if player:
            player.wait()
        player = subprocess.Popen(['afplay', wav])
if player:
    player.wait()
for f in os.listdir(tmp):
    os.remove(os.path.join(tmp, f))
os.rmdir(tmp)
