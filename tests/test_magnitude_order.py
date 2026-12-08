import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from tracker.core import connect,ingest
from tracker.workspace import Store
class MagnitudeOrderTests(unittest.TestCase):
    def test_order_and_filter(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'data.sqlite'
            with closing(connect(source)) as db:
                for day,rows in [('2025-01-01','AAA,I,2020,10\nBBB,I,2020,1\nCCC,I,2020,\n'),('2025-02-01','AAA,I,2020,11\nBBB,I,2020,10\nCCC,I,2020,2\n')]:
                    p=root/(day+'.csv');p.write_text('economy,indicator,year,value\n'+rows);ingest(db,p,day,'fixture','fixture')
            store=Store(source,'2025-01-01','2025-02-01',root)
            try:
                result=store.query('revisions',{'sort':['magnitude'],'limit':['1']})
                self.assertEqual(result['total'],2)
                self.assertEqual(result['rows'][0]['economy'],'BBB')
                self.assertAlmostEqual(result['rows'][0]['relative_magnitude'],18/11)
                result2=store.query('revisions',{'sort':['magnitude'],'limit':['1'],'offset':['1']})
                self.assertEqual(result2['rows'][0]['economy'],'AAA')
                self.assertEqual(store.query('revisions',{})['total'],3)
                with self.assertRaises(ValueError):store.query('metadata',{'sort':['magnitude']})
                with self.assertRaises(ValueError):store.query('revisions',{'sort':['unknown']})
            finally:store.db.close()
