"""Check the clipboard locally BEFORE any of it reaches Claude.

Usage: clip_check.py <out-file>
Prints exactly one verdict line and nothing from the clipboard itself:
  ok chars=N lines=N file=<out-file>   clipboard text saved to <out-file> (color codes removed)
  secret kinds=<list>                  looks like a secret; nothing was saved
  empty                                clipboard is empty or not text
Python 3.9+, no dependencies.
"""
import math
import os
import re
import subprocess
import sys
from collections import Counter

PATTERNS = {
    'private key': r'-----BEGIN [A-Z ]*PRIVATE KEY-----',
    'AWS key': r'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b',
    'GitHub token': r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b',
    'OpenAI/Anthropic key': r'\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}',
    'Slack token': r'\bxox[abprs]-[A-Za-z0-9-]{10,}',
    'Google API key': r'\bAIza[0-9A-Za-z_-]{35}\b',
    'Stripe key': r'\b[rs]k_(?:live|test)_[0-9A-Za-z]{20,}\b',
    'JWT': r'\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}',
    'password or secret assignment':
        r'(?i)(?<![a-z])(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)'
        r'(?![a-z])[\w-]*\s*[:=]\s*["\']?[^\s"\'<>{}$]{6,}',   # DB_PASSWORD=..., MY_SECRET_KEY: ...
    'connection string with password': r'\b[a-z][a-z0-9+.-]*://[^\s:/@]+:[^\s@/]{3,}@',
}
ANSI = re.compile(r'\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b[@-Z\\-_]')


def entropy(s):
    counts = Counter(s)
    return -sum(c / len(s) * math.log2(c / len(s)) for c in counts.values())


def secret_kinds(text):
    kinds = [name for name, pat in PATTERNS.items() if re.search(pat, text)]
    # Long random-looking tokens (keys with no known prefix), ignoring hex hashes like git SHAs.
    for tok in re.findall(r'[A-Za-z0-9+/_=-]{32,}', text):
        if re.fullmatch(r'[0-9a-f]+', tok) or re.fullmatch(r'[A-Za-z_-]+', tok):
            continue
        if entropy(tok) > 4.3 and re.search(r'\d', tok) and re.search(r'[A-Z]', tok) and re.search(r'[a-z]', tok):
            kinds.append('random-looking token')
            break
    return kinds


def main():
    out = sys.argv[1]
    env = dict(os.environ, LANG='en_US.UTF-8', LC_ALL='en_US.UTF-8')
    raw = subprocess.run(['pbpaste'], capture_output=True, env=env).stdout
    text = ANSI.sub('', raw.decode('utf-8', 'replace')).strip()
    if not text:
        print('empty')
        return
    kinds = secret_kinds(text)
    if kinds:
        print('secret kinds=' + ','.join(kinds))
        return
    with open(out, 'w', encoding='utf-8') as f:
        f.write(text)
    print(f'ok chars={len(text)} lines={text.count(chr(10)) + 1} file={out}')


if __name__ == '__main__':
    main()
