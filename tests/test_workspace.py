import tempfile
import unittest
from pathlib import Path
from tracker.core import connect,ingest
from tracker.workspace import Store
class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); root=Path(self.temp.name)
        db=root/'test.sqlite'; con=connect(db)
        for day,value in [('2025-01-01',1),('2025-02-01',2)]:
            p=root/(day+'.csv');p.write_text(f'economy,indicator,year,value\nXAA,I,2020,{value}\nXBB,I,2020,{value}\n')
            ingest(con,p,day,'fixture','fixture')
        con.close();self.store=Store(db,'2025-01-01','2025-02-01',root)
    def tearDown(self):self.store.db.close();self.temp.cleanup()
    def test_page(self):
        r=self.store.query('revisions',{'limit':['1'],'offset':['1']});self.assertEqual(r['total'],2);self.assertEqual(len(r['rows']),1)
    def test_filter(self):
        self.assertEqual(self.store.query('revisions',{'economy':['XAA']})['total'],1)
    def test_empty(self):
        self.assertEqual(self.store.query('ranking',{})['total'],0)
    def test_limits(self):
        with self.assertRaises(ValueError):self.store.query('revisions',{'limit':['101']})
    def test_injection(self):
        self.assertEqual(self.store.query('revisions',{'q':["' OR 1=1"]})['total'],0)
