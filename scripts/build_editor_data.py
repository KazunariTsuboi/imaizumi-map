#!/usr/bin/env python3
"""Publish original CSV text, not the lossy viewer catalog."""
import argparse
import hashlib
import json
import os
from pathlib import Path
if __package__:
    from .build_maps import build, norm, EXCLUDED_POINTS
else:
    from build_maps import build, norm, EXCLUDED_POINTS


def generate(source, destination):
    areas, _, _ = build(source)
    files = []
    for path in sorted(source.glob('*.csv')):
        raw = path.read_bytes()
        files.append({'name': path.name, 'area': norm(path.stem),
                      'sha256': hashlib.sha256(raw).hexdigest(), 'csv': raw.decode('utf-8')})
    if not files or len(files) != len(areas):
        raise ValueError('Editor source must be a nonempty flat CSV directory')
    version = hashlib.sha256(json.dumps([(f['name'], f['sha256']) for f in files]).encode()).hexdigest()
    data = {'version': 1, 'fingerprint': version, 'revision': os.environ.get('GITHUB_SHA', ''),
            'files': files, 'excluded': [list(p) for p in sorted(EXCLUDED_POINTS)]}
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'Editor source: {len(files)} CSV files')

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--output', type=Path, default=Path('dist/editor-data.json'))
    a = p.parse_args()
    generate(a.source, a.output)
