import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from openpyxl import Workbook
from tracker.core import connect, compare
from tracker.wdi import ingest_wdi, digest

CODE='SP.POP.TOTL'
class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.db=connect(':memory:')
    def tearDown(self): self.db.close(); self.tmp.cleanup()
    def book(self,name,values=(1,None),duplicate=False,code=CODE,years=(2020,2021)):
        p=self.root/name; wb=Workbook(); s=wb.active; s.title='Data';s.append(['Metadata']);s.append(['Country Name','Country Code','Indicator Name','Indicator Code',*years]);s.append(['Invented','XAA','Population',code,*values]);
        if duplicate:s.append(['Invented','XAA','Population',code,*values])
        wb.create_sheet('Series');wb.save(p);wb.close();return p
    def add(self,p,day='2025-01-01',start=2020,end=2021):
        return ingest_wdi(self.db,p,day,'https://example.invalid/fixture', [CODE],start,end)
    def test_manifest_and_missing(self):
        p=self.book('a.xlsx'); m=self.add(p);self.assertEqual(m['archive_sha256'],digest(p));self.assertEqual(m['observations'],2);self.assertEqual(m['missing'],1);self.assertEqual(m['header_row'],2);self.assertEqual(m['metadata_sheets'],['Series']);self.assertEqual(self.db.execute('SELECT source_row FROM wdi_series').fetchone()[0],3)
    def test_zip_and_revision(self):
        p=self.book('a.xlsx');self.add(p);q=self.book('b.xlsx',(2,3));z=self.root/'b.zip'
        with ZipFile(z,'w') as f:f.write(q,'nested/data.xlsx')
        m=self.add(z,'2025-02-01');self.assertEqual(m['member'],'nested/data.xlsx');self.assertEqual(m['workbook_sha256'],digest(q));r=compare(self.db,'2025-01-01','2025-02-01');self.assertEqual(r['counts'],{'revised':1,'value filled':1});self.assertEqual(r['changes'][0]['lineage'][1]['source_row'],3);self.assertEqual(r['manifests'][1]['member'],'nested/data.xlsx')
    def test_duplicate_rolls_back(self):
        with self.assertRaises(ValueError):self.add(self.book('a.xlsx',duplicate=True))
        self.assertEqual(self.db.execute('SELECT count(*) FROM releases').fetchone()[0],0)
    def test_missing_indicator_rolls_back(self):
        with self.assertRaises(ValueError):self.add(self.book('a.xlsx',code='OTHER'))
        self.assertEqual(self.db.execute('SELECT count(*) FROM releases').fetchone()[0],0)
    def test_scope_immutable(self):
        p=self.book('a.xlsx');m=self.add(p);self.assertEqual(self.add(p),m)
        with self.assertRaises(ValueError):self.add(p,end=2020)
    def test_scope_mismatch(self):
        p=self.book('a.xlsx');self.add(p);self.add(p,'2025-02-01',end=2020)
        with self.assertRaises(ValueError):compare(self.db,'2025-01-01','2025-02-01')
    def test_duplicate_year(self):
        with self.assertRaises(ValueError):self.add(self.book('a.xlsx',years=(2020,2020)))
    def test_zip_multiple_workbooks(self):
        p=self.book('a.xlsx');z=self.root/'a.zip'
        with ZipFile(z,'w') as f:f.write(p,'a.xlsx');f.write(p,'b.xlsx')
        with self.assertRaises(ValueError):self.add(z)

    def test_failed_import_can_be_retried(self):
        a=self.book('invalid.xlsx',values=(1,'not numeric'))
        with self.assertRaises(ValueError):self.add(a)
        for table in ('releases','observations','wdi_series','wdi_manifest'):
            self.assertEqual(self.db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
        valid=self.book('valid.xlsx',values=(1,2))
        self.assertEqual(self.add(valid)['observations'],2)
