import tempfile
import unittest
from pathlib import Path
from openpyxl import Workbook
from tracker.wdi import digest
from tracker.review_evidence import scan,same
class ReviewEvidenceTests(unittest.TestCase):
    def test_scan_distinguishes_absent_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'book.xlsx';w=Workbook();s=w.active;s.title='Data'
            s.append(['Country Name','Country Code','Indicator Name','Indicator Code',2020,2021])
            s.append(['Nigeria','NGA','Indicator','I',1,None]);w.save(p);w.close()
            m={'workbook_sha256':digest(p),'worksheet':'Data','header_row':1,'scope':{'start':1960,'end':2025}}
            items=[dict(economy=e,indicator='I',year=y) for e,y in [('NGA',2020),('NGA',2021),('NGA',2022),('GBR',2020)]]
            result=scan(p,m,items)
            self.assertEqual(result[('NGA','I',2020)]['observation']['cell'],'E2')
            self.assertTrue(same(result[('NGA','I',2020)]['observation'],'1.0',True))
            self.assertTrue(same(result[('NGA','I',2021)]['observation'],None,True))
            self.assertTrue(same(result[('NGA','I',2022)]['observation'],None,False))
            self.assertTrue(same(result[('GBR','I',2020)]['observation'],None,False))
            self.assertFalse(same(result[('NGA','I',2021)]['observation'],None,False))
