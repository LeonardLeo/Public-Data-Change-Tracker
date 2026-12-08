import unittest
from openpyxl import Workbook
from tracker.annotations import read_notes,compare_notes
class AnnotationTests(unittest.TestCase):
    def read(self,notes,table='footnote',head=None):
        w=Workbook();s=w.active;s.title=table
        s.append(head or ['CountryCode','Series Code','Year','Description'])
        for row in notes:s.append(row)
        return read_notes(w,table,{'NGA'},{'I'},1960,2025)
    def test_duplicate_notes_preserved(self):
        a=self.read([['NGA','I','YR2020','a'],['NGA','I',2020,'b']])
        b=self.read([['NGA','I',2020,'b'],['NGA','I',2020,'a']])
        self.assertEqual(compare_notes(a,b)['changes'],[])
        c=self.read([['NGA','I',2020,'a']])
        r=compare_notes(a,c)['changes'][0]
        self.assertEqual(r['old_rows'],[2,3]);self.assertEqual(r['year'],2020)
    def test_scope_and_invalid_year(self):
        a=self.read([['GBR','I',2020,'x'],['NGA','I',1950,'x'],['NGA','I','bad','x'],['NGA','I',2020,'x']])
        self.assertEqual(a['scoped_rows'],1);self.assertEqual(a['unparsed_year_rows'],1)
    def test_unknown_schema(self):
        a=self.read([],head=['Unknown','Description'])
        self.assertFalse(a['available']);self.assertFalse(compare_notes(a,a)['comparable'])
    def test_series_time(self):
        a=self.read([['I','YR2021','old']],table='series-time',head=['Series Code','Time Code','Description'])
        b=self.read([['I',2021,'new']],table='series-time',head=['Series Code','Time Code','Description'])
        self.assertEqual(compare_notes(a,b)['changes'][0]['new_rows'],[2])
