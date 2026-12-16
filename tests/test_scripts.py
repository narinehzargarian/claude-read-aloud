"""End-to-end tests for speak.sh, speak.py and read-clipboard.sh, in a sandbox HOME with fake
audio players, a fake clipboard and a fake Kokoro model (no sound, no MLX needed)."""
import os
import signal
import subprocess
import time
import unittest

from helpers import SKILL, Sandbox

SPEAK_SH = os.path.join(SKILL, 'speak.sh')
READ_CLIP = os.path.join(SKILL, 'read-clipboard.sh')


def wait_for(cond, timeout=10.0, step=0.05):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(step)
    return cond()


def put(path, text):
    with open(path, 'w') as f:
        f.write(text)


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class ScriptTestCase(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.py = self.sb.fake_python()
        self.pidfile = os.path.join(self.sb.state, 'speak.pid')
        self.playerfile = os.path.join(self.sb.state, 'player.pid')
        self.bystanders = []

    def tearDown(self):
        subprocess.run([SPEAK_SH, '--stop'], env=self.env(), capture_output=True)
        for p in self.bystanders:
            p.kill()
            p.wait()
        self.sb.cleanup()

    def env(self, **extra):
        return self.sb.env(**{'READ_ALOUD_PYTHON': self.py, **extra})

    def read_home(self, name):
        with open(os.path.join(self.sb.home, name), encoding='utf-8') as f:
            return f.read()

    def text_file(self, text='Hello there.'):
        path = os.path.join(self.sb.home, 'in.txt')
        with open(path, 'w') as f:
            f.write(text)
        return path

    def speak(self, *args, **env):
        return subprocess.run([SPEAK_SH, *args], capture_output=True, text=True, env=self.env(**env), timeout=30)

    def bystander(self):
        """An unrelated process whose PID we plant in the state files."""
        p = subprocess.Popen(['sleep', '60'])
        self.bystanders.append(p)
        return p

    def assert_clean_state(self):
        self.assertFalse(os.path.exists(self.pidfile), 'speak.pid left behind')
        self.assertFalse(os.path.exists(self.playerfile), 'player.pid left behind')
        self.assertEqual(self.sb.tmp_leftovers(), [], 'temp audio left behind')


class SpeakTests(ScriptTestCase):
    def test_plays_each_chunk_and_cleans_up(self):
        r = self.speak(self.text_file(), FAKE_CHUNKS='3')
        self.assertEqual(r.returncode, 0, r.stderr)
        log = self.sb.audio_log().splitlines()
        self.assertEqual(len(log), 3)
        self.assertTrue(all(l.startswith('afplay ') and l.endswith('.wav') for l in log))
        self.assert_clean_state()

    def test_voice_and_speed_passed_and_clamped(self):
        self.speak(self.text_file(), '--voice', 'bm_george', '--speed', '9')
        gen = self.read_home('generate.log')
        self.assertIn("'voice': 'bm_george'", gen)
        self.assertIn("'speed': 1.5", gen)
        self.assertIn("'lang_code': 'b'", gen)

    def test_unknown_voice_falls_back_to_default(self):
        self.speak(self.text_file(), '--voice', 'nope', '--speed', '0.1')
        gen = self.read_home('generate.log')
        self.assertIn("'voice': 'af_heart'", gen)
        self.assertIn("'speed': 0.5", gen)

    def test_kokoro_not_installed_uses_say(self):
        r = self.speak(self.text_file(), FAKE_MODE='import_error')
        self.assertIn('read-aloud: Kokoro is not installed', r.stderr)
        self.assertTrue(self.sb.audio_log().startswith('say -f '))
        self.assert_clean_state()

    def test_missing_model_says_to_reinstall(self):
        r = self.speak(self.text_file(), FAKE_MODE='fail_load')
        self.assertIn('model was not found, re-run install.sh', r.stderr)
        self.assertTrue(self.sb.audio_log().startswith('say -f '))
        self.assert_clean_state()

    def test_generation_failure_before_audio_uses_say(self):
        r = self.speak(self.text_file(), FAKE_MODE='fail_first')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('failed to generate speech (RuntimeError)', r.stderr)
        self.assertTrue(self.sb.audio_log().startswith('say -f '))
        self.assert_clean_state()

    def test_generation_failure_partway_reports_and_exits_1(self):
        r = self.speak(self.text_file(), FAKE_MODE='fail_after')
        self.assertEqual(r.returncode, 1)
        self.assertIn('stopped partway through', r.stderr)
        self.assertNotIn('say ', self.sb.audio_log())
        self.assert_clean_state()

    def test_no_python_at_all_uses_say(self):
        env = self.env(READ_ALOUD_PYTHON='/nonexistent', PATH=self.sb.bin)   # no python3 on PATH either
        r = subprocess.run(['/bin/zsh', SPEAK_SH, self.text_file()], capture_output=True, text=True, env=env)
        self.assertIn('no Python found', r.stderr)
        self.assertTrue(self.sb.audio_log().startswith('say -f '))

    def test_usage_errors(self):
        for args in ([], [os.path.join(self.sb.home, 'missing.txt')]):
            with self.subTest(args=args):
                r = self.speak(*args)
                self.assertEqual(r.returncode, 2)
                self.assertIn('usage:', r.stderr)

    def test_empty_text_file(self):
        r = self.speak(self.text_file('   \n'))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('nothing to read', r.stderr)
        self.assertEqual(self.sb.audio_log(), '')


class StopTests(ScriptTestCase):
    def start_long_read(self):
        p = subprocess.Popen([SPEAK_SH, self.text_file(), '--voice', 'af_heart'], env=self.env(
            FAKE_CHUNKS='5', FAKE_PLAY_SECONDS='5'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.assertTrue(wait_for(lambda: os.path.exists(self.playerfile)), 'read never started playing')
        return p

    def test_stop_ends_reading_quickly_and_cleans_up(self):
        p = self.start_long_read()
        t0 = time.time()
        r = self.speak('--stop')
        self.assertIn('read-aloud: stopped', r.stdout)
        p.wait(timeout=5)
        self.assertLess(time.time() - t0, 3)
        self.assert_clean_state()

    def test_stop_when_idle(self):
        r = self.speak('--stop')
        self.assertIn('nothing is playing', r.stdout)

    def test_stop_ignores_stale_pid_of_unrelated_process(self):
        victim = self.bystander()
        for f in (self.pidfile, self.playerfile):
            put(f, str(victim.pid))
        r = self.speak('--stop')
        self.assertIn('nothing is playing', r.stdout)
        self.assertTrue(alive(victim.pid), 'stop killed an unrelated process')
        self.assertFalse(os.path.exists(self.pidfile), 'stale speak.pid not cleared')

    def test_new_read_replaces_old_one(self):
        first = self.start_long_read()
        r = self.speak(self.text_file(), FAKE_CHUNKS='1')
        self.assertEqual(r.returncode, 0, r.stderr)
        first.wait(timeout=5)
        self.assert_clean_state()

    def test_new_read_ignores_stale_pid_of_unrelated_process(self):
        victim = self.bystander()
        for f in (self.pidfile, self.playerfile):
            put(f, str(victim.pid))
        r = self.speak(self.text_file(), FAKE_CHUNKS='1')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(alive(victim.pid), 'a new read killed an unrelated process')


class ReadClipboardTests(ScriptTestCase):
    def hotkey(self, *args, **env):
        return subprocess.run([READ_CLIP, *args], capture_output=True, text=True, env=self.env(**env), timeout=30)

    def test_reads_clipboard_and_returns_immediately(self):
        self.sb.set_clipboard('\x1b[32muser@host:~/x$ \x1b[0mgit status\nAll good.')
        t0 = time.time()
        r = self.hotkey(FAKE_PLAY_SECONDS='1')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLess(time.time() - t0, 2, 'hotkey should detach and return at once')
        gen_log = os.path.join(self.sb.home, 'generate.log')
        self.assertTrue(wait_for(lambda: os.path.exists(gen_log)))
        spoken = self.read_home('generate.log')
        self.assertIn('git status', spoken)
        self.assertNotIn('\\x1b', spoken)
        self.assertNotIn('user@host', spoken)
        self.assertTrue(wait_for(lambda: not os.path.exists(self.pidfile) and not self.sb.tmp_leftovers()))

    def test_empty_clipboard_reads_nothing(self):
        r = self.hotkey()
        self.assertEqual(r.returncode, 0, r.stderr)
        time.sleep(0.5)
        self.assertEqual(self.sb.audio_log(), '')
        self.assertEqual(self.sb.tmp_leftovers(), [])

    def test_second_press_stops_reading(self):
        self.sb.set_clipboard('A long passage to read.')
        self.hotkey(FAKE_CHUNKS='5', FAKE_PLAY_SECONDS='5')
        self.assertTrue(wait_for(lambda: os.path.exists(self.playerfile)), 'never started')
        reader = int(open(self.pidfile).read())
        r = self.hotkey()
        self.assertIn('stopped', r.stdout)
        self.assertTrue(wait_for(lambda: not alive(reader), timeout=3), 'reader still running')
        self.assertTrue(wait_for(lambda: not self.sb.tmp_leftovers(), timeout=3))

    def test_stale_pid_does_not_turn_press_into_stop(self):
        victim = self.bystander()
        put(self.pidfile, str(victim.pid))
        self.sb.set_clipboard('Read me please.')
        r = self.hotkey()
        self.assertNotIn('stopped', r.stdout)
        self.assertTrue(alive(victim.pid), 'hotkey killed an unrelated process')
        self.assertTrue(wait_for(lambda: os.path.exists(os.path.join(self.sb.home, 'generate.log'))),
                        'clipboard was not read')

    def test_non_ascii_survives_without_locale(self):
        self.sb.set_clipboard('Build → done café 日本')
        self.hotkey(LANG='', LC_ALL='')
        gen_log = os.path.join(self.sb.home, 'generate.log')
        self.assertTrue(wait_for(lambda: os.path.exists(gen_log)))
        self.assertIn("'Build to done café 日本'", self.read_home('generate.log'))

    def test_copy_selection_flag_still_reads(self):
        self.sb.set_clipboard('Selected text.')
        r = self.hotkey('--copy-selection')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(wait_for(lambda: os.path.exists(os.path.join(self.sb.home, 'generate.log'))))


class QuickActionStdinTests(ScriptTestCase):
    """read-clipboard.sh --stdin: the macOS Quick Action hands the selection over on stdin."""

    def press(self, text, *args, **env):
        return subprocess.run([READ_CLIP, '--stdin', *args], input=text, capture_output=True, text=True,
                              env=self.env(**env), timeout=30)

    def generated(self):
        gen_log = os.path.join(self.sb.home, 'generate.log')
        self.assertTrue(wait_for(lambda: os.path.exists(gen_log)), 'nothing was read')
        return self.read_home('generate.log')

    def hotkey_log(self):
        try:
            with open(os.path.join(self.sb.state, 'hotkey.log'), encoding='utf-8') as f:
                return f.read().splitlines()
        except FileNotFoundError:
            return []

    def test_reads_stdin_not_the_clipboard(self):
        self.sb.set_clipboard('CLIPBOARD TEXT')
        t0 = time.time()
        r = self.press('The selected sentence.', FAKE_PLAY_SECONDS='1')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLess(time.time() - t0, 2, 'the Quick Action should return at once')
        spoken = self.generated()
        self.assertIn('The selected sentence.', spoken)
        self.assertNotIn('CLIPBOARD', spoken)
        self.assertTrue(wait_for(lambda: not os.path.exists(self.pidfile) and not self.sb.tmp_leftovers()))

    def test_stdin_is_cleaned_like_the_clipboard(self):
        self.press('\x1b[32muser@host:~/x$ \x1b[0mgit status\nBuild → done café 日本', LANG='', LC_ALL='')
        spoken = self.generated()
        self.assertIn('git status', spoken)
        self.assertIn('Build to done café 日本', spoken)
        self.assertNotIn('\\x1b', spoken)
        self.assertNotIn('user@host', spoken)

    def test_empty_stdin_reads_nothing_even_with_a_clipboard(self):
        self.sb.set_clipboard('Should not be read.')
        r = self.press('')
        self.assertEqual(r.returncode, 0, r.stderr)
        time.sleep(0.5)
        self.assertEqual(self.sb.audio_log(), '')
        self.assertFalse(os.path.exists(os.path.join(self.sb.home, 'generate.log')))
        self.assertEqual(self.sb.tmp_leftovers(), [])
        self.assertTrue(any('nothing to read (no text selected)' in line for line in self.hotkey_log()))

    def test_text_with_leading_dashes_and_backslashes_is_kept(self):
        # print -rn must not treat the text as options or escapes.
        self.press('-n --stop \\n stays literal')
        self.assertIn('--stop', self.generated())

    def test_second_press_stops_reading(self):
        self.press('A long passage to read.', FAKE_CHUNKS='5', FAKE_PLAY_SECONDS='5')
        self.assertTrue(wait_for(lambda: os.path.exists(self.playerfile)), 'never started')
        reader = int(open(self.pidfile).read())
        r = self.press('Some other selection.')
        self.assertIn('stopped', r.stdout)
        self.assertTrue(wait_for(lambda: not alive(reader), timeout=3), 'reader still running')
        self.assertTrue(wait_for(lambda: not self.sb.tmp_leftovers(), timeout=3))
        self.assertTrue(any('toggle' in line for line in self.hotkey_log()))

    def test_press_is_logged(self):
        self.press('Logged text.')
        self.generated()
        log = self.hotkey_log()
        self.assertTrue(any('pressed args=--stdin' in line for line in log), log)
        self.assertTrue(any('reading 12 characters' in line for line in log), log)

    def test_long_hotkey_log_is_trimmed_to_about_200_lines(self):
        os.makedirs(self.sb.state, exist_ok=True)
        put(os.path.join(self.sb.state, 'hotkey.log'), ''.join(f'old line {i}\n' for i in range(500)))
        self.press('')
        log = self.hotkey_log()
        self.assertLessEqual(len(log), 205, "trimmed to the last 200, plus this press's own lines")
        self.assertNotIn('old line 0', log)
        self.assertIn('nothing to read', log[-1])
        self.assertEqual([n for n in os.listdir(self.sb.state) if n.startswith('hotkey.log.')], [],
                         'trim temp file left behind')

    def test_short_hotkey_log_is_not_trimmed(self):
        os.makedirs(self.sb.state, exist_ok=True)
        put(os.path.join(self.sb.state, 'hotkey.log'), ''.join(f'old line {i}\n' for i in range(300)))
        self.press('')
        log = self.hotkey_log()
        self.assertEqual(log[0], 'old line 0')
        self.assertGreater(len(log), 300)


class SkillFileTests(unittest.TestCase):
    def test_skills_never_use_heredocs_for_spoken_text(self):
        root = os.path.dirname(SKILL)
        for path in ('read-aloud/SKILL.md', 'read-selected/SKILL.md'):
            with self.subTest(path=path):
                with open(os.path.join(root, path)) as f:
                    text = f.read()
                self.assertNotIn("<<'EOF'", text)
                self.assertNotIn('<<EOF', text)
                self.assertIn('Write tool', text)

    def test_read_selected_never_runs_pbpaste_directly(self):
        with open(os.path.join(os.path.dirname(SKILL), 'read-selected/SKILL.md')) as f:
            text = f.read()
        self.assertIn('clip_check.py', text)
        self.assertNotIn('\n   pbpaste', text)


if __name__ == '__main__':
    unittest.main()
