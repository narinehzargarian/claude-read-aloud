import os
import subprocess
import sys
import unittest

from helpers import SKILL
import clean


class CleanTextTests(unittest.TestCase):
    def c(self, text):
        return clean.clean(text)

    def test_strips_ansi_color_codes(self):
        self.assertEqual(self.c('\x1b[32mgreen\x1b[0m text'), 'green text')

    def test_strips_osc_sequences(self):
        self.assertEqual(self.c('\x1b]0;title\x07hello'), 'hello')

    def test_strips_shell_prompts(self):
        for line in ('narineh@mini claude-read-aloud % git status', '(venv) user@host:~/x$ git status',
                     '~/dev ❯ git status', '$ git status'):
            with self.subTest(line=line):
                self.assertEqual(self.c(line), 'git status')

    def test_keeps_text_that_looks_like_prompts(self):
        self.assertEqual(self.c('a > b is fine'), 'a > b is fine')
        self.assertEqual(self.c('~20% faster'), 'about 20 percent faster')   # "~20%" is not a "~ %" prompt

    def test_markdown_headings_lists_links(self):
        out = self.c('# Title\n- item one\n1. step [docs](https://x.y/z)')
        self.assertEqual(out, 'Title\nitem one\nstep docs')

    def test_bare_url_becomes_domain(self):
        self.assertEqual(self.c('see https://www.github.com/a/b/c?q=1'), 'see a link to github.com')

    def test_bold_and_italic_removed_but_snake_case_kept(self):
        out = self.c('**Important**: call raw_decode in __init__.py and *really* check my_var_name')
        self.assertEqual(out, 'Important: call raw_decode in __init__.py and really check my_var_name')

    def test_markdown_table_becomes_comma_separated(self):
        out = self.c('| Model | Size |\n|---|---|\n| qwen | 3.4 GB |')
        self.assertEqual(out, 'Model , Size\nqwen , 3.4 gigabytes')

    def test_units_and_symbols_spelled_out(self):
        self.assertEqual(self.c('~20% faster → 5 ms'), 'about 20 percent faster to 5 milliseconds')

    def test_check_marks_dropped_crosses_spoken(self):
        self.assertEqual(self.c('✓ Done'), 'Done')
        self.assertEqual(self.c('✗ test_x'), 'failed test_x')

    def test_box_drawing_and_spinners_removed(self):
        self.assertEqual(self.c('╭──╮\n│ ok │\n⠋ Loading'), 'ok\nLoading')

    def test_long_paths_shortened_to_file_name(self):
        out = self.c('File "/opt/homebrew/lib/python3.12/json/decoder.py", line 3')
        self.assertIn('"decoder.py"', out)
        self.assertNotIn('/opt/', out)

    def test_ls_permissions_removed(self):
        out = self.c('-rw-r--r--@ 1 me staff 3142 Dec 15 15:52 clean.py')
        self.assertTrue(out.startswith('1 me staff'))

    def test_closed_code_block_summarised(self):
        out = self.c('Before\n```\n1\n2\n3\n4\n5\n```\nAfter')
        self.assertEqual(out, 'Before\n1\n2\n3\nThere is a 5 line code block here.\nAfter')

    def test_short_code_block_read_without_notice(self):
        self.assertEqual(self.c('```\nx=1\n```\nAfter'), 'x=1\nAfter')

    def test_unclosed_code_block_keeps_following_text(self):
        out = self.c('Intro\n```python\na=1\nb=2\nc=3\nd=4\ne=5\nAfter text that matters')
        self.assertIn('After text that matters', out)
        self.assertNotIn('```', out)
        self.assertNotIn('`python', out)

    def test_punctuation_only_lines_dropped(self):
        self.assertEqual(self.c('hello\n-----\n***\nworld'), 'hello\nworld')

    def test_long_text_truncated_with_notice(self):
        out = self.c('Word. ' * 5000)
        self.assertLessEqual(len(out), clean.MAX_CHARS + 60)
        self.assertTrue(out.endswith('The selection was too long, so I stopped here.'))

    def test_empty_input(self):
        self.assertEqual(self.c(''), '')
        self.assertEqual(self.c('\n\n   \n'), '')


class CleanCliTests(unittest.TestCase):
    """The script is run by the hotkey with arbitrary locales and bytes."""

    def run_cli(self, data, **env):
        e = {'PATH': '/usr/bin:/bin', **env}
        return subprocess.run([sys.executable, '-I', os.path.join(SKILL, 'clean.py')],
                              input=data, capture_output=True, env=e)

    def test_utf8_output_without_locale(self):
        r = self.run_cli('Build → done café 日本'.encode('utf-8'), LC_ALL='C', LANG='C')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.decode('utf-8'), 'Build to done café 日本')

    def test_invalid_bytes_do_not_crash(self):
        r = self.run_cli(b'caf\xe9 ok')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('ok', r.stdout.decode('utf-8'))

    def test_runs_on_system_python_39(self):
        if not os.path.exists('/usr/bin/python3'):
            self.skipTest('no /usr/bin/python3')
        r = subprocess.run(['/usr/bin/python3', '-I', os.path.join(SKILL, 'clean.py')],
                           input=b'**hi** https://a.b/c', capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, b'hi a link to a.b')


if __name__ == '__main__':
    unittest.main()
