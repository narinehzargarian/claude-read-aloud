"""Make copied text (terminal output, markdown, logs) sound natural when spoken.

Reads stdin, writes cleaned text to stdout. Runs entirely on the Mac; no model, no network.
Works on Python 3.9+ (no third-party packages).
"""
import re
import sys

MAX_CHARS = 20000

ANSI = re.compile(r'\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b[@-Z\\-_]')
BOX = re.compile('[─-▟■-◿⠀-⣿]+')      # box drawing, blocks, shapes, braille spinners
# shell prompts: "(venv) user@host dir % ", "user@host:~/x$ ", "~/dev ❯ ", "$ "
PROMPT = re.compile(r'^\s*(?:\(\S+\)\s*)?(?:[\w.-]+@[\w.-]+(?::\S*)?(?:\s+\S+)?|~(?:/\S*)?|/\S*)?\s*[$%#❯➜>]\s+')
PATH = re.compile(r'(?<![\w:])(?:~|\.{1,2})?(?:/[^\s/"\',:]+){2,}/([^\s/"\',:]+)')   # /a/b/c/file.py -> file.py
PERMS = re.compile(r'(?<!\S)[-dlcbps][-rwxsStT]{9}[@+.]?(?!\S)')
URL = re.compile(r'https?://(?:www\.)?([^/\s]+)\S*')
WORDS = {'~': ' about ', '→': ' to ', '->': ' to ', '=>': ' to ', '&': ' and ', '≤': ' at most ',
         '≥': ' at least ', '×': ' times ', '…': '...',
         '✗': ' failed ', '✘': ' failed '}
SYMBOLS = '✓✔✅☑'   # check marks are visual only; the word next to them says it
UNITS = [(r'(\d)\s?GB\b', r'\1 gigabytes'), (r'(\d)\s?MB\b', r'\1 megabytes'), (r'(\d)\s?KB\b', r'\1 kilobytes'),
         (r'(\d)\s?TB\b', r'\1 terabytes'), (r'(\d)\s?ms\b', r'\1 milliseconds'), (r'(\d)%', r'\1 percent')]


def clean(text):
    text = ANSI.sub('', text).replace('\r\n', '\n').replace('\r', '\n')
    lines = text.split('\n')
    fences = [i for i, l in enumerate(lines) if l.strip().startswith('```')]
    unmatched = fences[-1] if len(fences) % 2 else None   # selection ends inside a code block:
    out, in_code, code_lines = [], False, 0               # ignore that fence so nothing after it is lost
    for i, line in enumerate(lines):
        if i == unmatched:
            continue                                      # just a marker; the lines after it read as text
        if line.strip().startswith('```'):
            if in_code:
                out.append(f'There is a {code_lines} line code block here.' if code_lines > 3 else '')
            in_code, code_lines = not in_code, 0
            continue
        if in_code:
            code_lines += 1
            if code_lines <= 3:
                out.append(line)
            continue
        line = PROMPT.sub('', line)
        if re.fullmatch(r'\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*', line):   # markdown table rule
            continue
        line = line.replace('|', ', ')
        line = re.sub(r'^\s{0,3}#{1,6}\s+', '', line)                  # headings
        line = re.sub(r'^\s*(?:[-*+]|\d+[.)])\s+', '', line)            # list markers
        line = re.sub(r'!?\[([^\]]+)\]\([^)]+\)', r'\1', line)          # [text](link) -> text
        line = URL.sub(lambda m: f'a link to {m.group(1)}', line)
        line = re.sub(r'`([^`]*)`', r'\1', line)
        line = re.sub(r'(?<![\w*])(\*\*|\*)(?=[^\s*_])(.+?)(?<=[^\s*_])\1(?![\w*])', r'\2', line)   # bold/italic, not snake_case
        line = PATH.sub(r'\1', line)
        line = PERMS.sub('', line)
        line = line.translate({ord(c): ' ' for c in SYMBOLS})
        line = BOX.sub(' ', line)
        for k, v in WORDS.items():
            line = line.replace(k, v)
        for pat, rep in UNITS:
            line = re.sub(pat, rep, line)
        line = re.sub(r'[=#*<>{}\[\]\\^]{2,}', ' ', line)               # leftover symbol runs
        line = re.sub(r'\s+', ' ', line).strip(' ,')
        if line and not re.search(r'[A-Za-z0-9]', line):               # pure punctuation
            continue
        out.append(line)
    spoken = '\n'.join(l for l in out if l)
    spoken = re.sub(r'\n{3,}', '\n\n', spoken).strip()
    if len(spoken) > MAX_CHARS:
        cut = spoken.rfind('.', 0, MAX_CHARS)
        spoken = spoken[:cut + 1 if cut > MAX_CHARS // 2 else MAX_CHARS] + \
            '\nThe selection was too long, so I stopped here.'
    return spoken


if __name__ == '__main__':
    # Always UTF-8, whatever locale the launcher gave us; bad bytes become U+FFFD instead of crashing.
    data = sys.stdin.buffer.read().decode('utf-8', 'replace')
    sys.stdout.buffer.write(clean(data).encode('utf-8'))
