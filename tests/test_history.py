import tempfile
import unittest
from pathlib import Path
from tracker.core import connect, ingest
from tracker.history import readonly, catalog, options, history
from contextlib import closing

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'test.sqlite'
        with closing(connect(self.path)) as db:
            for day,kind,rows in [('2025-01-28','fixture','XAA,I,2020,1\nXAA,I,2021,\n'),('2025-12-19','fixture','XAA,I,2020,2\nXAA,I,2022,3\n'),('2025-06-01','official','XAA,I,2020,99\n')]:
                f=self.path.parent/(day+'.csv');f.write_text('economy,indicator,year,value\n'+rows);ingest(db,f,day,'test',kind)
        self.db=readonly(self.path);self.releases=catalog(self.db,'2025-12-19')
    def tearDown(self):self.db.close();self.tmp.cleanup()
    def test_compatible(self):self.assertEqual([r['id'] for r in self.releases],['2025-01-28','2025-12-19'])
    def test_cutoff(self):
        r=history(self.db,self.releases,'XAA','I','2025-07-01',2020,2022)
        self.assertEqual(r['selected'],'2025-01-28');self.assertEqual(r['rows'][0]['values'][0]['value'],'1')
        self.assertTrue(r['rows'][1]['values'][0]['present']);self.assertIsNone(r['rows'][1]['values'][0]['value'])
        self.assertFalse(r['rows'][2]['values'][0]['present'])
    def test_before_first(self):self.assertIsNone(history(self.db,self.releases,'XAA','I','2020-01-01',2020,2022)['selected'])
    def test_later_values(self):
        r=history(self.db,self.releases,'XAA','I','2025-12-19',2020,2022)
        self.assertEqual([x['value'] for x in r['rows'][0]['values']],['1','2'])
    def test_window(self):
        with self.assertRaises(ValueError):history(self.db,self.releases,'XAA','I','2025-12-19',1800,2200)
    def test_options(self):self.assertEqual(options(self.db,self.releases),{'economies':['XAA'],'indicators':['I']})
    def test_read_only(self):
        import sqlite3
        with self.assertRaises(sqlite3.OperationalError):self.db.execute("DELETE FROM observations")
