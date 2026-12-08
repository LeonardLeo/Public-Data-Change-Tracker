import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from tracker.core import connect,ingest
from tracker.workspace import Store
class NoChangeTests(unittest.TestCase):
    def test_unchanged_release_retains_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source.sqlite'
            with closing(connect(source)) as db:
                for day in ('2026-10-08','2026-11-11'):
                    f=root/(day+'.csv');f.write_text('economy,indicator,year,value\nNGA,I,2020,2\nGBR,I,2021,\n')
                    ingest(db,f,day,'fixture','fixture')
            store=Store(source,'2026-10-08','2026-11-11',root)
            try:
                self.assertTrue(store.summary['unchanged_pair'])
                self.assertEqual(store.summary['counts'],{'unchanged':2})
                self.assertEqual(store.summary['indicators'],['I'])
                self.assertEqual(store.summary['economies'],['GBR','NGA'])
                self.assertEqual(store.summary['overview']['cells'][0]['rate'],0)
                self.assertEqual(store.query('revisions',{})['rows'],[])
                self.assertFalse(store.summary['ranking_available'])
            finally:store.db.close()
