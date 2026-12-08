import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from apply_editor_export import plan

class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.data = self.root/'data'
        self.data.mkdir()
        self.raw = '番号,座標\n"1","35.1, 139.1"\n'.encode()
        (self.data/'2-1-1.csv').write_bytes(self.raw)
        (self.data/'2-1-2.csv').write_bytes(self.raw)
        self.m = {'version':1,'mode':'changes','added':['2-1-3.csv'],'updated':[],'deleted':['2-1-1.csv'],'before':{'2-1-1.csv':hashlib.sha256(self.raw).hexdigest()}}
    def tearDown(self): self.tmp.cleanup()
    def make_zip(self):
        p=self.root/'update.zip'
        with ZipFile(p,'w') as z:
            z.writestr('changes.json',json.dumps(self.m))
            z.writestr('data/2-1-3.csv',self.raw)
        return ZipFile(p)
    def test_rename_plan(self):
        with self.make_zip() as z: groups,payload=plan(z,self.data)
        self.assertEqual(groups['deleted'],{'2-1-1.csv'})
        self.assertEqual(payload,{'2-1-3.csv':self.raw})
        self.assertTrue((self.data/'2-1-1.csv').exists())
    def test_stale_source(self):
        (self.data/'2-1-1.csv').write_bytes(b'new')
        with self.make_zip() as z, self.assertRaisesRegex(ValueError,'Source changed'): plan(z,self.data)
    def test_existing_destination(self):
        (self.data/'2-1-3.csv').write_bytes(self.raw)
        with self.make_zip() as z, self.assertRaisesRegex(ValueError,'already exists'): plan(z,self.data)
    def test_unsafe_filename(self):
        self.m['added']=['../2-1-3.csv']
        with self.make_zip() as z, self.assertRaisesRegex(ValueError,'Invalid CSV'): plan(z,self.data)
    def test_all_deleted(self):
        (self.data/'2-1-2.csv').unlink()
        self.m['added']=[]
        with self.make_zip() as z, self.assertRaisesRegex(ValueError,'delete all'): plan(z,self.data)

if __name__=='__main__': unittest.main()
