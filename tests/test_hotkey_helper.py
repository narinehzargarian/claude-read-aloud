"""Tests for the global hotkey helper (macos/hotkey/main.swift and macos/install_hotkey.sh).
Nothing is installed or started: the Swift source is only compiled into a temp folder."""
import os
import shutil
import subprocess
import tempfile
import unittest

from helpers import REPO

SWIFT = os.path.join(REPO, 'macos', 'hotkey', 'main.swift')
INSTALL = os.path.join(REPO, 'macos', 'install_hotkey.sh')


class HotkeyHelperTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swiftc'), 'needs the Swift compiler')
    def test_swift_helper_compiles_and_rejects_bad_options(self):
        with tempfile.TemporaryDirectory() as d:
            exe = os.path.join(d, 'read-aloud-hotkey')
            r = subprocess.run(['swiftc', '-o', exe, SWIFT], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            # Bad options exit with 2 before registering any shortcut.
            for args in (['--key', '1'], ['--mods', 'hyper'], ['--mods', '']):
                with self.subTest(args=args):
                    r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=20)
                    self.assertEqual(r.returncode, 2, r.stderr)

    def test_install_script_syntax(self):
        r = subprocess.run(['zsh', '-n', INSTALL], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_install_script_rejects_unknown_options_without_installing(self):
        r = subprocess.run(['zsh', INSTALL, '--bogus'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn('usage', r.stderr)

    def test_install_script_rejects_bad_values_before_installing(self):
        # Each must fail in the checks, before swiftc, launchctl or any file is touched.
        bad = [['--key', '1'], ['--key', 'rr'], ['--mods', 'hyper'], ['--mods', 'control,meta'],
               ['--mods', ''], ['--voice', 'robot'], ['--speed', '3'], ['--speed', 'fast'],
               ['--speed', '0.2'], ['--key']]
        env = dict(os.environ, PATH='/usr/bin:/bin')   # a swiftc here would only be reached on a bug
        for args in bad:
            with self.subTest(args=args):
                r = subprocess.run(['zsh', INSTALL, *args], capture_output=True, text=True, env=env, timeout=20)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertNotIn('Started', r.stdout)

    def test_helper_stops_without_copying_while_reading(self):
        with open(SWIFT) as f:
            src = f.read()
        handler = src[src.index('func handlePress()'):]
        self.assertLess(handler.index('if isReading()'), handler.index('pressCommandC()'),
                        'a stop press must not send Cmd-C or wait for a copy')
        self.assertIn('read-aloud/speak.py', src[src.index('func isReading()'):])

    def test_taken_shortcut_exits_zero_so_launchd_does_not_retry(self):
        with open(SWIFT) as f:
            src = f.read()
        tail = src[src.index('RegisterEventHotKey('):]
        self.assertIn('exit(0)', tail[:tail.index('app.run()')])

    def test_rebuilds_only_when_the_source_changes(self):
        # A rebuild re-signs the app, and macOS then drops its Accessibility permission.
        with open(INSTALL) as f:
            src = f.read()
        self.assertIn('hotkey-build.sha256', src)
        self.assertIn('shasum -a 256 "$here/hotkey/main.swift"', src)
        build = src.index('swiftc -O')
        self.assertLess(src.index('if (( built ))'), build, 'swiftc must only run when a rebuild is needed')
        self.assertIn('--rebuild', src)

    def test_agent_passes_voice_and_speed(self):
        with open(INSTALL) as f:
            src = f.read()
        self.assertIn('READ_ALOUD_VOICE', src)
        self.assertIn('READ_ALOUD_SPEED', src)

    def test_helper_runs_the_reader_and_labels_its_presses(self):
        with open(SWIFT) as f:
            src = f.read()
        self.assertIn('~/.claude/skills/read-aloud/read-clipboard.sh', src)
        self.assertIn('READ_ALOUD_LAUNCHER', src)
        self.assertIn('modifiersHeld', src, 'Cmd-C must wait until the hotkey is released')
        with open(os.path.join(REPO, 'read-aloud', 'read-clipboard.sh')) as f:
            self.assertIn('READ_ALOUD_LAUNCHER', f.read())

    def test_installer_and_readme_mention_it(self):
        with open(os.path.join(REPO, 'install.sh')) as f:
            self.assertIn('macos/install_hotkey.sh', f.read())
        with open(os.path.join(REPO, 'README.md')) as f:
            self.assertIn('install_hotkey.sh --remove', f.read())


if __name__ == '__main__':
    unittest.main()
