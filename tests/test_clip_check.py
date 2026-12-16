import os
import secrets
import subprocess
import sys
import unittest

from helpers import SKILL, Sandbox
import clip_check

# Built at runtime so no real-looking secret sits in the repo.
AWS = 'AKIA' + 'ABCDEFGHIJKLMNOP'
GH = 'ghp_' + 'aB3' * 12
ANT = 'sk-ant-' + 'api03-' + 'x' * 30
SLACK = 'xoxb-' + '1234567890-abcdef'
GOOGLE = 'AIza' + 'A' * 35
STRIPE = 'sk_live_' + 'a1' * 12
JWT = 'eyJ' + 'a' * 12 + '.eyJ' + 'b' * 12 + '.' + 'c' * 12


class SecretKindsTests(unittest.TestCase):
    def kinds(self, text):
        return clip_check.secret_kinds(text)

    def test_detects_known_secret_formats(self):
        cases = {
            f'export AWS_ACCESS_KEY_ID={AWS}': 'AWS key',
            f'token: {GH}': 'GitHub token',
            f'ANTHROPIC_API_KEY={ANT}': 'OpenAI/Anthropic key',
            f'slack {SLACK}': 'Slack token',
            f'key {GOOGLE}': 'Google API key',
            f'stripe {STRIPE}': 'Stripe key',
            f'Authorization: Bearer {JWT}': 'JWT',
            '-----BEGIN OPENSSH PRIVATE KEY-----': 'private key',
            'postgres://admin:s3cretpw@db.example.com/app': 'connection string with password',
        }
        for text, kind in cases.items():
            with self.subTest(kind=kind):
                self.assertIn(kind, self.kinds(text))

    def test_detects_password_assignments(self):
        for text in ('DB_PASSWORD=hunter2hunter', 'MY_SECRET_KEY: abcdef123456', "password = 'correcthorse'",
                     'client_secret="abcdefgh"', 'api-key: 0123456789ab'):
            with self.subTest(text=text):
                self.assertIn('password or secret assignment', self.kinds(text))

    def test_detects_random_looking_token(self):
        self.assertIn('random-looking token', self.kinds('auth ' + secrets.token_urlsafe(40)))

    def test_ordinary_text_passes(self):
        for text in ('The password field is required.', 'passwords: see the docs', 'Set api_key in settings',
                     '4cdbe9aae8f31c0439131bba3a9e89388bd25a1f Add read-selected skill',
                     '-rw-r--r--  1 me staff 3142 Dec 15 15:52 clean.py',
                     'json.decoder.JSONDecodeError: Expecting property name enclosed in double quotes',
                     'https://github.com/narinehzargarian/claude-read-aloud',
                     'café → done ✓'):
            with self.subTest(text=text):
                self.assertEqual(self.kinds(text), [])


class ClipCheckCliTests(unittest.TestCase):
    """Runs the script against a fake pbpaste; it must never print clipboard contents."""

    def setUp(self):
        self.sb = Sandbox()
        self.out = os.path.join(self.sb.home, 'clip.txt')

    def tearDown(self):
        self.sb.cleanup()

    def run_check(self):
        r = subprocess.run([sys.executable, '-I', os.path.join(SKILL, 'clip_check.py'), self.out],
                           capture_output=True, text=True, env=self.sb.env())
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_ok_saves_text_without_color_codes(self):
        self.sb.set_clipboard('\x1b[31mred\x1b[0m line\nsecond café')
        verdict = self.run_check()
        self.assertEqual(verdict, f'ok chars={len("red line" + chr(10) + "second caf" + chr(233))} lines=2 file={self.out}')
        self.assertEqual(open(self.out, encoding='utf-8').read(), 'red line\nsecond café')

    def test_secret_reports_kind_and_saves_nothing(self):
        self.sb.set_clipboard(f'export AWS_ACCESS_KEY_ID={AWS}')
        verdict = self.run_check()
        self.assertEqual(verdict, 'secret kinds=AWS key')
        self.assertNotIn(AWS, verdict)
        self.assertFalse(os.path.exists(self.out))

    def test_empty_clipboard(self):
        self.assertEqual(self.run_check(), 'empty')
        self.sb.set_clipboard('  \n\x1b[0m \n')
        self.assertEqual(self.run_check(), 'empty')
        self.assertFalse(os.path.exists(self.out))

    def test_verdict_never_contains_clipboard_text(self):
        self.sb.set_clipboard('very private sentence')
        self.assertNotIn('private', self.run_check())


if __name__ == '__main__':
    unittest.main()
