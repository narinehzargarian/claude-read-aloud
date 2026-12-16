"""Read a text file aloud with Kokoro-82M on Apple Silicon (MLX), falling back to macOS `say`.

Usage: speak.py <text-file> [--voice af_heart] [--speed 1.0]
Audio for chunk N+1 is generated while chunk N plays, so speech starts quickly.

Stopping: send SIGTERM to the PID in ~/.local/share/read-aloud/speak.pid (speak.sh --stop does this).
Only this script's own player is stopped, and its temp audio files are removed.
Messages meant for the user start with "read-aloud:" on stderr.
"""
import argparse
import contextlib
import os
import signal
import subprocess
import sys
import tempfile

VOICES = {'af_heart', 'af_bella', 'am_michael', 'bf_emma', 'bm_george'}
MODEL = 'mlx-community/Kokoro-82M-bf16'
STATE = os.path.expanduser('~/.local/share/read-aloud')
PIDFILE = os.path.join(STATE, 'speak.pid')
PLAYERFILE = os.path.join(STATE, 'player.pid')   # lets --stop silence audio instantly

player = None          # the current afplay/say process (only ever ours)
stopped = False        # set when asked to stop, so we can skip the slow library teardown


def note(msg):
    print(f'read-aloud: {msg}', file=sys.stderr, flush=True)


def command_of(pid):
    r = subprocess.run(['ps', '-p', str(pid), '-o', 'command='], capture_output=True, text=True)
    return r.stdout.strip()


def stop_player():
    if player and player.poll() is None:
        player.terminate()
        try:
            player.wait(timeout=2)
        except subprocess.TimeoutExpired:
            player.kill()


def on_term(signum, frame):
    global stopped
    stopped = True
    stop_player()
    raise SystemExit(0)   # unwinds through the finally blocks, so temp files are removed


def start(cmd):
    global player
    player = subprocess.Popen(cmd)
    with open(PLAYERFILE, 'w') as f:
        f.write(str(player.pid))


def say_fallback(path, reason):
    note(f'{reason}; using the macOS say voice instead')
    start(['say', '-f', path])
    player.wait()


def main():
    global player
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--voice', default='af_heart')
    ap.add_argument('--speed', type=float, default=1.0)
    args = ap.parse_args()

    try:
        text = open(args.file, encoding='utf-8').read().strip()
    except OSError as e:
        sys.exit(f'read-aloud: cannot read {args.file}: {e.strerror}')
    if not text:
        sys.exit('read-aloud: nothing to read (the text file is empty)')
    voice = args.voice if args.voice in VOICES else 'af_heart'
    speed = max(0.5, min(1.5, args.speed))

    # A new read replaces any read already playing.
    os.makedirs(STATE, exist_ok=True)
    try:
        old = int(open(PIDFILE).read().strip())
        # Only signal PIDs that are really ours: a stale PID file may name a reused PID.
        if old != os.getpid() and 'read-aloud/speak.py' in command_of(old):
            os.kill(old, signal.SIGTERM)
            with contextlib.suppress(OSError, ValueError):
                ppid = int(open(PLAYERFILE).read().strip())
                if command_of(ppid).split(' ')[0] in ('afplay', 'say'):
                    os.kill(ppid, signal.SIGTERM)
    except (OSError, ValueError):
        pass
    with open(PIDFILE, 'w') as f:
        f.write(str(os.getpid()))
    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)

    try:
        os.environ.setdefault('HF_HUB_OFFLINE', '1')   # never download while speaking
        try:
            with contextlib.redirect_stdout(sys.stderr):
                from mlx_audio.tts.utils import load_model
                import numpy as np
                import soundfile as sf
        except ImportError:
            return say_fallback(args.file, 'Kokoro is not installed (run install.sh)')
        try:
            with contextlib.redirect_stdout(sys.stderr):
                model = load_model(MODEL)
        except Exception:
            return say_fallback(args.file, 'the Kokoro voice model was not found, re-run install.sh to download it')

        played = False
        with tempfile.TemporaryDirectory(prefix='read-aloud-') as tmp:
            try:
                with contextlib.redirect_stdout(sys.stderr):
                    for i, result in enumerate(model.generate(text, voice=voice, speed=speed,
                                                              lang_code='b' if voice.startswith('b') else 'a')):
                        wav = os.path.join(tmp, f'{i:04d}.wav')
                        sf.write(wav, np.asarray(result.audio), result.sample_rate, subtype='PCM_16')
                        if player:
                            player.wait()
                        start(['afplay', wav])
                        played = True
                if player:
                    player.wait()
            except Exception as e:
                stop_player()
                if not played:
                    return say_fallback(args.file, f'Kokoro failed to generate speech ({type(e).__name__})')
                note(f'Kokoro stopped partway through ({type(e).__name__}: {str(e)[:200]})')
                sys.exit(1)
    finally:
        stop_player()
        try:
            if open(PIDFILE).read().strip() == str(os.getpid()):
                os.remove(PIDFILE)
                os.remove(PLAYERFILE)
        except OSError:
            pass
        if stopped:            # temp files are already gone; unloading MLX/torch can take seconds
            sys.stderr.flush()
            os._exit(0)


if __name__ == '__main__':
    main()
