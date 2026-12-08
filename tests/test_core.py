import csv
import tempfile
import unittest
from pathlib import Path
from tracker.core import connect,ingest,compare,number,report

class Engine(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.db=connect(':memory:')
    def tearDown(self): self.db.close(); self.tmp.cleanup()
    def add(self,day,rows,kind='fixture'):
        p=self.root/(day+'.csv')
        with p.open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['economy','indicator','year','value']);w.writerows(rows)
        return ingest(self.db,p,day,'fixture source',kind)
    def pair(self,a,b):
        self.add('2025-01-01',a); self.add('2025-02-01',b)
        return compare(self.db,'2025-01-01','2025-02-01')
    def test_exact_revision(self):
        r=self.pair([('XAA','I',2020,'0.1')],[('XAA','I',2020,'0.3')])
        self.assertEqual(r['changes'][0]['delta'],'0.2');self.assertEqual(r['changes'][0]['relative'],'200')
    def test_equivalent_decimal(self):
        self.assertEqual(self.pair([('XAA','I',2020,'1.0')],[('XAA','I',2020,'1.00')])['counts'],{'unchanged':1})
    def test_zero_baseline(self): self.assertIsNone(self.pair([('XAA','I',2020,0)],[('XAA','I',2020,1)])['changes'][0]['relative'])
    def test_missing_distinctions(self):
        r=self.pair([('XAA','I',2020,''),('XAA','I',2021,2),('XAA','I',2022,'')],[('XAA','I',2020,1),('XAA','I',2021,''),('XAA','I',2023,'')]);self.assertEqual(r['counts'],{'value filled':1,'value withdrawn':1,'removed record':1,'added record':1})
    def test_idempotent(self):
        rows=[('XAA','I',2020,1)];self.assertTrue(self.add('2025-01-01',rows));self.assertFalse(self.add('2025-01-01',rows))
    def test_immutable(self):
        self.add('2025-01-01',[('XAA','I',2020,1)])
        with self.assertRaises(ValueError):self.add('2025-01-01',[('XAA','I',2020,2)])
    def test_duplicate_rollback(self):
        with self.assertRaises(Exception):self.add('2025-01-01',[('XAA','I',2020,1),('XAA','I',2020,2)])
        self.assertEqual(self.db.execute('select count(*) from releases').fetchone()[0],0)
    def test_empty_rollback(self):
        with self.assertRaises(ValueError): self.add('2025-01-01',[])
        self.assertEqual(self.db.execute('select count(*) from releases').fetchone()[0],0)
    def test_nonfinite(self):
        for x in ('NaN','Infinity','abc','1e999'):
            with self.assertRaises(ValueError): number(x)
    def test_wrong_order(self):
        with self.assertRaises(ValueError):compare(self.db,'2025-02-01','2025-01-01')
    def test_mixed_sources(self):
        self.add('2025-01-01',[('XAA','I',2020,1)]);self.add('2025-02-01',[('XAA','I',2020,2)],'official')
        with self.assertRaises(ValueError):compare(self.db,'2025-01-01','2025-02-01')
    def test_html_escape(self):
        self.pair([('XAA','</script>',2020,1)],[('XAA','</script>',2020,2)]);p=self.root/'report.html';report(self.db,'2025-01-01','2025-02-01',p);self.assertIn(r'\u003c/script\u003e',p.read_text())
    def test_missing_both(self):self.assertEqual(self.pair([('XAA','I',2020,'')],[('XAA','I',2020,'..')])['counts'],{'unchanged':1})
    def test_invalid_year_rollback(self):
        with self.assertRaises(ValueError):self.add('2025-01-01',[('XAA','I',3000,1)])
        self.assertEqual(self.db.execute('select count(*) from releases').fetchone()[0],0)
if __name__=='__main__':unittest.main()
