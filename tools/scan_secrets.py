"""Dependency-free secret guard; reports file/line/rule, never matched values.

Default scans tracked working-tree files; --staged scans Git index contents.
This guards the current tree/new commits, not the intentionally retained Git
history. Rules are heuristic and do not replace provider-side secret scanning.
"""
import argparse
from pathlib import Path
import re
import subprocess
import sys

PLACEHOLDER = re.compile(r'^(?:your_[a-z0-9_]+|PASSWORD|<[^>]+>|\$\{[^}]+\}|isolated-oracle-tests-not-a-live-session-key)$', re.I)
RULES = {
    'Google client secret': re.compile(r'GOCSPX-[A-Za-z0-9_-]{16,}'),
    'private key': re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----'),
    'AWS access key': re.compile(r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
    'GitHub token': re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b'),
    'provider key in URL': re.compile(r'apiKey=[A-Za-z0-9_-]{20,}'),
}
URL_PASSWORD = re.compile(r'[a-z][a-z0-9+.-]*://[^\s:/\x27\x22]+:([^\s@/\x27\x22]+)@', re.I)
ASSIGNMENT = re.compile(r'^\s*(?:GOOGLE_CLIENT_SECRET|GEOAPIFY_API_KEY|SESSION_SECRET|ORACLE_PASSWORD|ORACLE_WALLET_PASSWORD)\s*=\s*[\x27\x22]?([A-Za-z0-9_+/=.-]{12,})', re.M)


def findings(path, data):
    name = Path(path).name.lower()
    parts = Path(path).parts
    sensitive_path = (name.startswith('.env') and name != '.env.example' and not name.endswith('.example'))
    sensitive_path |= any(part.lower().startswith('wallet') for part in parts)
    sensitive_path |= name.endswith(('.pem', '.key', '.p12', '.pfx', '.sso', '.jks', '.keystore'))
    sensitive_path |= name in ('tnsnames.ora', 'sqlnet.ora') or name.startswith(('cwallet.', 'ewallet.'))
    if sensitive_path:
        yield 1, 'secret/Wallet file must not be tracked'
    if b'\x00' in data:
        return
    content = data.decode('utf-8', errors='replace')
    for number, line in enumerate(content.splitlines(), 1):
        for rule, pattern in RULES.items():
            if pattern.search(line):
                yield number, rule
        for match in URL_PASSWORD.finditer(line):
            if not PLACEHOLDER.fullmatch(match[1]):
                yield number, 'embedded URL password'
        for match in ASSIGNMENT.finditer(line):
            if not PLACEHOLDER.fullmatch(match[1]):
                yield number, 'literal secret assignment'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staged', action='store_true')
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    git_args = ['diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z'] if args.staged else ['ls-files', '-z']
    paths = subprocess.check_output(['git', *git_args], cwd=args.repo).decode().split('\0')
    count = 0
    for path in filter(None, paths):
        if args.staged:
            data = subprocess.check_output(['git', 'show', ':' + path], cwd=args.repo)
        else:
            file = args.repo / path
            if not file.is_file():
                continue
            data = file.read_bytes()
        for line, rule in findings(path, data):
            print(f'{path}:{line}: {rule} [value redacted]')
            count += 1
    print(f'Secret guard: {count} finding(s).')
    return 1 if count else 0


if __name__ == '__main__':
    sys.exit(main())
