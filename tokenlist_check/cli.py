import json
import sys
from typing import Callable, Dict, List, TextIO

from .checks import check_list
from .load import InputError, MAX_BYTES, parse_bytes
from .model import Report

USAGE = 'usage: python3 -B -m tokenlist_check [--json] LIST.json'
FOOTER = ('not checked: whether a token is real, safe or worth holding; anything on chain; '
          'tokenMap, keywords, the list logoURI, tag names and descriptions, and what is inside '
          'extensions; version bumps between list versions. The schema and the list owner win.')


def read_file(path: str) -> bytes:
    try:
        with open(path, 'rb') as source:
            return source.read(MAX_BYTES + 1)
    except OSError:
        raise InputError('cannot read the file')


def render(name: str, report: Report) -> str:
    lines = ['%s %s %s %s: %s' % (name, f.index, f.check_id, f.severity, f.message)
             for f in report.findings]
    lines.append('result tokens=%d errors=%d warnings=%d infos=%d' %
                 (report.tokens, report.count('error'), report.count('warning'), report.count('info')))
    lines.append(FOOTER)
    return '\n'.join(lines) + '\n'


def to_json(name: str, report: Report) -> Dict:
    return {'file': name, 'tokens': report.tokens,
            'findings': [{'index': f.index, 'check': f.check_id, 'severity': f.severity, 'message': f.message}
                         for f in report.findings],
            'errors': report.count('error'), 'warnings': report.count('warning'),
            'infos': report.count('info'), 'not_checked': FOOTER}


def main(argv: List[str], stdout: TextIO, stderr: TextIO, reader: Callable[[str], bytes] = read_file) -> int:
    names = []
    use_json = False
    problem = ''
    for arg in argv:
        if arg == '--json':
            if use_json:
                problem = '--json given twice'
                break
            use_json = True
        elif arg.startswith('-'):
            problem = 'unknown option ' + arg
            break
        else:
            names.append(arg)
    if not problem and len(names) != 1:
        problem = 'give exactly one LIST.json'
    if problem:
        stderr.write('error: %s\n%s\n' % (problem, USAGE))
        return 2
    name = names[0]
    try:
        report = check_list(parse_bytes(reader(name)))
    except InputError as exc:
        stderr.write('%s: input error: %s\n' % (name, exc.message))
        return 2
    stdout.write(json.dumps(to_json(name, report), indent=2) + '\n' if use_json else render(name, report))
    return 1 if report.has_error else 0


def main_cli() -> int:
    """Console-script entry point: run main() on the process arguments."""
    return main(sys.argv[1:], sys.stdout, sys.stderr)
