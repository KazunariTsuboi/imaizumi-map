#!/usr/bin/env python3
"""Build the public site from source; never publish documentation or reports."""
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
if __package__:
    from .build_maps import norm
    from .build_editor_data import generate
else:
    from build_maps import norm
    from build_editor_data import generate

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = 'https://kazunaritsuboi.github.io/imaizumi-map/'
WEB_FILES = ('index.html', 'editor.html', 'editor.css', 'editor.js',
             'editor-core.js', 'sheet-links.js')


def build_site(root=ROOT):
    root = Path(root).resolve()
    source, output, dist = (root / p for p in ('data', 'output', 'dist'))
    files = sorted(source.glob('*.csv'))
    if not files:
        raise ValueError('No CSV files in data/')
    subprocess.run([sys.executable, str(ROOT / 'scripts/build_maps.py'),
                    str(source), '--output', str(output), '--base-url', BASE_URL],
                   check=True)
    areas = json.loads((output / 'catalog.json').read_text(encoding='utf-8'))['areas']
    if Counter(norm(p.stem) for p in files) != Counter(a['a'] for a in areas):
        raise ValueError('Catalog does not match flat CSV directory')
    if len(areas) > 5000:
        raise ValueError('Too many areas for viewer')
    # Do not remove the last build until a new site has been assembled.
    with tempfile.TemporaryDirectory(prefix='.site-', dir=root) as tmp:
        stage = Path(tmp) / 'site'
        stage.mkdir()
        for name in WEB_FILES:
            shutil.copy2(root / 'web' / name, stage / name)
        shutil.copy2(output / 'catalog.json', stage / 'catalog.json')
        generate(source, stage / 'editor-data.json')
        links = root / 'config' / 'sheet-links.json'
        if links.is_file():
            shutil.copy2(links, stage / 'sheet-links.json')
        if dist.exists():
            shutil.rmtree(dist)
        stage.rename(dist)
    print(f'Public site: {dist} ({len(areas)} areas)')


if __name__ == '__main__':
    build_site()
