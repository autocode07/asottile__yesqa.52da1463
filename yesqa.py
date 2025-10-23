from __future__ import absolute_import
from __future__ import print_function
from __future__ import unicode_literals

import argparse
import collections
import os.path
import re
import subprocess
import sys
import tempfile

import tokenize_rt

NOQA_FILE_RE = re.compile('^# flake8[:=]\s*noqa', re.I)
NOQA_RE = re.compile('# noqa(: ([a-z][0-9]+([,\s]+)?)+)?', re.I)
SEP_RE = re.compile('[,\s]+')


def _run_flake8(filename):
    cmd = (sys.executable, '-mflake8', '--format=%(row)d\t%(code)s', filename)
    out, _ = subprocess.Popen(cmd, stdout=subprocess.PIPE).communicate()
    ret = collections.defaultdict(set)
    for line in out.decode().splitlines():
        lineno, code = line.split('\t')
        ret[int(lineno)].add(code)
    return ret


def _remove_comment(tokens, i):
    if i > 0 and tokens[i - 1].name == tokenize_rt.UNIMPORTANT_WS:
        del tokens[i - 1:i + 1]
    else:
        del tokens[i]


def _remove_comments(tokens):
    tokens = list(tokens)
    for i, token in reversed(tuple(enumerate(tokens))):
        if token.name == 'COMMENT':
            _remove_comment(tokens, i)
    return tokens


def _rewrite_noqa_comment(tokens, i, flake8_results):
    # find logical lines that this noqa comment may affect
    lines = set()
    j = i
    while j >= 0 and tokens[j].name not in {'NL', 'NEWLINE'}:
        t = tokens[j]
        if t.line is not None:
            lines.update(range(t.line, t.line + t.src.count('\n') + 1))
        j -= 1

    lints = set()
    for line in lines:
        lints.update(flake8_results[line])

    token = tokens[i]
    match = NOQA_RE.match(token.src)

    # exclude all lints on the line but no lints
    if not lints:
        _remove_comment(tokens, i)
    elif match.group().lower() != '# noqa':
        codes = set(SEP_RE.split(match.group(1)[2:]))
        expected_codes = codes & lints
        if expected_codes != codes:
            comment = '# noqa: {}'.format(','.join(sorted(expected_codes)))
            tokens[i] = token._replace(src=NOQA_RE.sub(comment, token.src))


def fix_file(filename):
    """TODO: Implement this function"""
    # Check if file has file-level noqa
    with open(filename, 'rb') as f:
        first_line = f.readline().decode('UTF-8', 'replace')
        if NOQA_FILE_RE.match(first_line):
            return 0
    
    # Get flake8 results
    flake8_results = _run_flake8(filename)
    
    # Read and tokenize the file
    with open(filename, 'rb') as f:
        original_contents = f.read()
    
    try:
        tokens = tokenize_rt.src_to_tokens(original_contents.decode('UTF-8'))
    except tokenize_rt.TokenizeError:
        return 0
    
    # Process noqa comments
    for i, token in enumerate(tokens):
        if token.name == 'COMMENT' and NOQA_RE.match(token.src):
            _rewrite_noqa_comment(tokens, i, flake8_results)
    
    # Convert back to source
    new_contents = tokenize_rt.tokens_to_src(tokens).encode('UTF-8')
    
    # Write back if changed
    if new_contents != original_contents:
        with open(filename, 'wb') as f:
            f.write(new_contents)
        return 1
    
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('filenames', nargs='*')
    args = parser.parse_args(argv)

    retv = 0
    for filename in args.filenames:
        retv |= fix_file(filename)
    return retv


if __name__ == '__main__':
    exit(main())
