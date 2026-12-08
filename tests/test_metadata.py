import unittest
from openpyxl import Workbook
from tracker.metadata import read_table, compare_tables
class MetadataTests(unittest.TestCase):
    def table(self,definition,code='I',extra=False):
        w=Workbook(); s=w.active;s.title='Series'
        s.append(['Series Code','Long definition']+(['Unit'] if extra else []))
        s.append([code,definition]+(['years'] if extra else []))
        return read_table(w,'series',{'I'},{'series code'})
    def test_change(self):
        r=compare_tables(self.table('old'),self.table('new'))
        self.assertEqual(r['changes'][0]['field'],'long definition')
        self.assertEqual(r['changes'][0]['new_row'],2)
    def test_whitespace(self):
        self.assertEqual(compare_tables(self.table(' A  B '),self.table('a b'))['changes'],[])
    def test_added_field(self):
        self.assertEqual(compare_tables(self.table('a'),self.table('a',extra=True))['changes'][0]['kind'],'field added')
    def test_removed_key(self):
        self.assertEqual(compare_tables(self.table('a'),self.table('a',code='J'))['changes'][0]['kind'],'record removed')
    def test_missing_sheet(self):
        r=read_table(Workbook(),'series',{'I'},{'series code'})
        self.assertFalse(compare_tables(r,self.table('a'))['comparable'])

class ClassificationTests(unittest.TestCase):
    def test_blank_region_not_assumed_aggregate(self):
        from tracker.metadata import classify_country
        table={'available':True,'rows':{
            'AAA':{'row':2,'values':{'region':'Europe','income group':'High income'}},
            'BBB':{'row':3,'values':{'region':None}},
            'CCC':{'row':4,'values':{'region':'Aggregates'}}}}
        result=classify_country(table)
        self.assertEqual(result['AAA']['scope'],'region assigned')
        self.assertEqual(result['BBB']['scope'],'unclassified')
        self.assertEqual(result['CCC']['scope'],'aggregate')
