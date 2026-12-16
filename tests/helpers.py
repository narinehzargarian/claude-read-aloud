"""Shared helpers: a sandbox HOME and fake audio/clipboard commands, so tests never play sound,
touch the real clipboard, or the user's ~/.local/share/read-aloud state."""
import os
import stat
import sys
import tempfile
import shutil

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(REPO, 'read-aloud')
sys.path.insert(0, SKILL)


def write_exec(path, body):
    with open(path, 'w') as f:
        f.write(body)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)


class Sandbox:
    """A temp HOME with fake `say`, `afplay`, `pbpaste` and `osascript` first on PATH.

    - say/afplay log their arguments to $HOME/audio.log and sleep $FAKE_PLAY_SECONDS (default 0).
    - pbpaste prints the bytes of $HOME/clipboard (empty if missing).
    - osascript does nothing (no notifications, no keystrokes).
    """

    def __init__(self):
        self.home = tempfile.mkdtemp(prefix='read-aloud-test-')
        self.bin = os.path.join(self.home, 'bin')
        os.makedirs(self.bin)
        log = os.path.join(self.home, 'audio.log')
        for name in ('say', 'afplay'):
            write_exec(os.path.join(self.bin, name),
                       f'#!/bin/sh\necho "{name} $*" >> "{log}"\nsleep "${{FAKE_PLAY_SECONDS:-0}}"\n')
        write_exec(os.path.join(self.bin, 'pbpaste'),
                   f'#!/bin/sh\n[ -f "{self.home}/clipboard" ] && cat "{self.home}/clipboard"\nexit 0\n')
        write_exec(os.path.join(self.bin, 'osascript'), '#!/bin/sh\nexit 0\n')
        self.state = os.path.join(self.home, '.local', 'share', 'read-aloud')
        os.makedirs(self.state)

    def fake_python(self):
        """A python launcher with fake mlx_audio/numpy/soundfile, for use as READ_ALOUD_PYTHON.

        The scripts run it as `python -I file ...`; -I would hide PYTHONPATH, so the wrapper drops it.
        FAKE_MODE: ok (default, FAKE_CHUNKS chunks), import_error, fail_load, fail_first, fail_after.
        """
        pkg = os.path.join(self.home, 'fakepy')
        os.makedirs(os.path.join(pkg, 'mlx_audio', 'tts'), exist_ok=True)
        for p in ('mlx_audio/__init__.py', 'mlx_audio/tts/__init__.py'):
            open(os.path.join(pkg, p), 'w').close()
        with open(os.path.join(pkg, 'mlx_audio', 'tts', 'utils.py'), 'w') as f:
            f.write('''import os
MODE = os.environ.get('FAKE_MODE', 'ok')
if MODE == 'import_error':
    raise ImportError('no mlx here')
class R:
    sample_rate = 24000
    audio = [0.0] * 10
class M:
    def generate(self, text, **kw):
        with open(os.path.join(os.environ['HOME'], 'generate.log'), 'a') as f:
            f.write(repr((text, kw)) + '\\n')
        if MODE == 'fail_first':
            raise RuntimeError('simulated crash')
        for i in range(int(os.environ.get('FAKE_CHUNKS', '3'))):
            yield R()
            if MODE == 'fail_after':
                raise RuntimeError('simulated crash')
def load_model(name):
    if MODE == 'fail_load':
        raise FileNotFoundError(name)
    return M()
''')
        with open(os.path.join(pkg, 'numpy.py'), 'w') as f:
            f.write('def asarray(x):\n    return x\n')
        with open(os.path.join(pkg, 'soundfile.py'), 'w') as f:
            f.write('def write(path, data, rate, subtype=None, format=None):\n    open(path, "wb").write(b"RIFF")\n')
        launcher = os.path.join(self.home, 'fake-python')
        write_exec(launcher, f'#!/bin/sh\n[ "$1" = "-I" ] && shift\n'
                             f'PYTHONPATH="{pkg}" exec "{sys.executable}" "$@"\n')
        return launcher

    def env(self, **extra):
        e = {'HOME': self.home, 'PATH': f'{self.bin}:/usr/bin:/bin:/usr/sbin:/sbin',
             'TMPDIR': os.path.join(self.home, 'tmp') + '/'}
        os.makedirs(e['TMPDIR'], exist_ok=True)
        e.update(extra)
        return e

    def set_clipboard(self, data):
        with open(os.path.join(self.home, 'clipboard'), 'wb') as f:
            f.write(data.encode('utf-8') if isinstance(data, str) else data)

    def audio_log(self):
        try:
            with open(os.path.join(self.home, 'audio.log')) as f:
                return f.read()
        except FileNotFoundError:
            return ''

    def tmp_leftovers(self):
        return [n for n in os.listdir(os.path.join(self.home, 'tmp')) if n.startswith('read-aloud')]

    def cleanup(self):
        shutil.rmtree(self.home, ignore_errors=True)
