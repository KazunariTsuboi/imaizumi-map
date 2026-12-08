#!/usr/bin/env python3
"""Review/apply an editor ZIP to a local checkout. Never commits or pushes."""
import argparse
import csv
import hashlib
import io
import json
import re
import unicodedata
from pathlib import Path
from zipfile import ZipFile


def filename(s):
    if not isinstance(s, str) or '/' in s or '\\' in s or not s.endswith('.csv'):
        raise ValueError(f'Invalid CSV filename: {s!r}')
    normalized = unicodedata.normalize('NFKC', s[:-4]).strip().translate(str.maketrans({c:'-' for c in '−–—ｰー‐'}))
    if not re.fullmatch(r'\d+(?:-\d+)+', normalized):
        raise ValueError(f'Invalid area: {s}')
    return s


def plan(z, data):
    names = z.namelist()
    if len(names) != len(set(names)) or 'changes.json' not in names:
        raise ValueError('Invalid ZIP or duplicate entries')
    m = json.loads(z.read('changes.json'))
    if m.get('version') != 1 or m.get('mode') not in ('all','changes'):
        raise ValueError('Unsupported manifest')
    groups = {}
    for kind in ('added','updated','deleted'):
        if not isinstance(m.get(kind), list):
            raise ValueError(f'Invalid list: {kind}')
        values = [filename(s) for s in m[kind]]
        if len(values) != len(set(values)):
            raise ValueError(f'Duplicate entries: {kind}')
        groups[kind] = set(values)
    added, updated, deleted = (groups[k] for k in ('added','updated','deleted'))
    if added & updated or added & deleted or updated & deleted:
        raise ValueError('Overlapping change types')
    before = m.get('before', {})
    if set(before) != updated | deleted:
        raise ValueError('Incomplete source hashes')
    for name in updated | deleted:
        path = data / name
        if not path.is_file() or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != before[name]:
            raise ValueError(f'Source changed or missing: {name}. Reload editor before applying.')
    for name in added:
        if (data/name).exists() or (data/name).is_symlink():
            raise ValueError(f'New area already exists: {name}')
    payload = {}
    for name in sorted(added | updated):
        raw = z.read('data/'+name)
        rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True))
        if not rows or rows[0] != ['番号','座標']:
            raise ValueError(f'Invalid header: {name}')
        payload[name] = raw
    remaining = {p.name for p in data.glob('*.csv')} - deleted | added
    if not remaining:
        raise ValueError('Cannot delete all areas')
    # Validate the final set against the viewer's normalization rule.
    normalized = [unicodedata.normalize('NFKC', s[:-4]).strip().translate(str.maketrans({c:'-' for c in '−–—ｰー‐'})) for s in remaining]
    if len(normalized) != len(set(normalized)):
        raise ValueError('Duplicate normalized area numbers')
    return groups, payload


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('zip', type=Path)
    p.add_argument('--data', type=Path, default=Path('data'))
    p.add_argument('--apply', action='store_true', help='Write files; default is dry run')
    a = p.parse_args()
    if not a.data.is_dir():
        p.error('data directory not found')
    try:
        with ZipFile(a.zip) as z:
            groups, payload = plan(z, a.data)
        for kind, names in groups.items():
            for name in sorted(names):
                print(f'{kind:7} {name}')
        if a.apply:
            for name, raw in payload.items():
                (a.data/name).write_bytes(raw)
            for name in sorted(groups['deleted']):
                (a.data/name).unlink()
            print('Applied locally. Review git diff; no commit or push was performed.')
        else:
            print('Dry run OK. Use --apply to write the files.')
    except (ValueError, OSError, KeyError, TypeError, csv.Error) as e:
        p.error(str(e))

if __name__ == '__main__':
    main()
