import tempfile
import unittest
from pathlib import Path
from tracker.journal import Journal, Conflict, record_key

class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'journal.sqlite';self.j=Journal(self.path)
    def tearDown(self):self.tmp.cleanup()
    def test_persistence_and_history(self):
        first=self.j.append('a','investigate','Check source',0)['current']
        second=Journal(self.path).append('a','explained','Revised definition',first['event_id'])
        self.assertEqual(second['current']['state'],'explained')
        self.assertEqual(len(second['history']),2)
        self.assertEqual(self.j.get('a'),second)
    def test_conflict(self):
        self.j.append('a','no action','',0)
        with self.assertRaises(Conflict):self.j.append('a','unreviewed','',0)
    def test_validation(self):
        for state,note,expected in [('invalid','',0),('investigate',' ',0),('explained','x'*1001,0),('no action','',True)]:
            with self.assertRaises(ValueError):self.j.append('a',state,note,expected)
    def test_key_is_bound_to_snapshot(self):
        r=[{'id':'a','sha256':'first'},{'id':'b','sha256':'second'}];row={'economy':'NGA','indicator':'I','year':2020}
        a=record_key(r,row);r[0]['sha256']='different';self.assertNotEqual(a,record_key(r,row))
        self.assertNotEqual(a,record_key(r,dict(row,year=2021)))
    def test_other_key_unreviewed(self):
        self.j.append('a','no action','',0)
        self.assertEqual(self.j.get('b')['current']['state'],'unreviewed')
