import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from tracker.core import connect,ingest
from tracker.workspace import Store

class CacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.source=self.root/'source.sqlite';self.artifacts=self.root/'artifacts';self.artifacts.mkdir()
        self.cache=self.root/'cache';self.journal=self.root/'journal.sqlite'
        with closing(connect(self.source)) as db:
            for day,v in [('2025-01-01','1'),('2025-02-01','2')]:
                f=self.root/(day+'.csv');f.write_text('economy,indicator,year,value\nNGA,I,2020,'+v+'\n')
                ingest(db,f,day,'fixture','fixture')
    def tearDown(self):self.tmp.cleanup()
    def store(self):
        return Store(self.source,'2025-01-01','2025-02-01',self.artifacts,self.journal,self.cache)
    def test_warm_exact_match_and_journal_separation(self):
        a=self.store()
        try:
            self.assertEqual(a.summary['cache_status'],'miss')
            result=a.query('revisions',{});key=result['rows'][0]['decision_key'];token=a.token
            a.save_decision(key,'investigate','check',0)
        finally:a.db.close()
        b=self.store()
        try:
            self.assertEqual(b.summary['cache_status'],'hit')
            self.assertEqual(result,b.query('revisions',{}))
            self.assertNotEqual(token,b.token)
            self.assertEqual(b.decision(key)['current']['note'],'check')
            raw=b.db.execute('SELECT summary FROM cache_manifest').fetchone()[0]
            self.assertNotIn('decision_token',raw)
            self.assertFalse(b.db.execute("SELECT 1 FROM sqlite_master WHERE name='decisions'").fetchone())
        finally:b.db.close()
    def test_artifact_change_invalidates(self):
        a=self.store();a.db.close()
        (self.artifacts/'benchmark.json').write_text('{}')
        b=self.store()
        try:self.assertEqual(b.summary['cache_status'],'miss')
        finally:b.db.close()
    def test_corruption_rebuilds(self):
        a=self.store();a.db.close()
        next(self.cache.glob('*.sqlite')).write_bytes(b'corrupt')
        b=self.store()
        try:self.assertEqual(b.summary['cache_status'],'miss')
        finally:b.db.close()
    def test_source_change_invalidates(self):
        a=self.store();a.db.close()
        with closing(connect(self.source)) as db,db:
            db.execute("UPDATE observations SET value='3' WHERE release_id='2025-02-01'")
        b=self.store()
        try:
            self.assertEqual(b.summary['cache_status'],'miss')
            self.assertEqual(b.query('revisions',{})['rows'][0]['new'],'3')
        finally:b.db.close()
