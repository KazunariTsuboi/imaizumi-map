import json
import tempfile
import unittest
from pathlib import Path
from scripts.build_site import ROOT, WEB_FILES, build_site


class SiteBuildTest(unittest.TestCase):
    def test_public_boundary_and_optional_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('data', 'web', 'docs', 'config'):
                (root / name).mkdir()
            csv = root / 'data' / '2-1-1.csv'
            csv.write_text('番号,座標\n1,"35.4,139.4"\n', encoding='utf-8')
            for name in WEB_FILES:
                (root / 'web' / name).write_bytes((ROOT / 'web' / name).read_bytes())
            (root / 'docs' / 'private-note.md').write_text('not a website')
            links = root / 'config' / 'sheet-links.json'
            links.write_text('{"version":1,"links":{}}', encoding='utf-8')
            build_site(root)
            dist = root / 'dist'
            self.assertEqual({p.name for p in dist.iterdir()},
                             set(WEB_FILES) | {'catalog.json', 'editor-data.json', 'sheet-links.json'})
            self.assertEqual(json.loads((dist / 'catalog.json').read_text())['areas'][0]['a'], '2-1-1')
            self.assertEqual(len(json.loads((dist / 'editor-data.json').read_text())['files']), 1)
            links.unlink()
            build_site(root)
            self.assertFalse((dist / 'sheet-links.json').exists())
            csv.unlink()
            with self.assertRaises(ValueError):
                build_site(root)
            self.assertTrue((dist / 'catalog.json').is_file())
