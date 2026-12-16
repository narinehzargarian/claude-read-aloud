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
