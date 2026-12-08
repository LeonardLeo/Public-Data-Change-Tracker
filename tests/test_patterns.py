import unittest
from tracker.patterns import profiles
class PatternTests(unittest.TestCase):
    def test_profiles_only_numeric_revisions(self):
        result={'releases':[{'id':'2025-01-01'},{'id':'2025-12-19'}],'changes':[
            {'economy':'AAA','indicator':'I','year':2000,'old':'10','new':'11','status':'revised'},
            {'economy':'AAA','indicator':'I','year':2024,'old':'10','new':'9','status':'revised'},
            {'economy':'BBB','indicator':'I','year':2020,'old':None,'new':'5','status':'filled'}]}
        rows=profiles(result)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['revision_count'],2)
        self.assertEqual(rows[0]['positive_fraction'],.5)
        self.assertEqual(rows[0]['older_fraction'],.5)
