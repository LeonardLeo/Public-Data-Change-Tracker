import unittest
from tracker.review_sample import prepare
class ReviewSampleTests(unittest.TestCase):
    def test_deterministic_blinded_and_unlabelled(self):
        result={'releases':[{'id':'a','source':'a','sha256':'a'},{'id':'b','source':'b','sha256':'b'}],
                'changes':[{'economy':'NGA','indicator':'I','year':y,'old':'1','new':'2','status':'revised'} for y in range(2000,2010)]}
        a=prepare(result,per_stratum=2)
        self.assertEqual(a,prepare(dict(result,changes=list(reversed(result['changes']))),per_stratum=2))
        self.assertEqual(len(a['samples']),2)
        self.assertTrue(all(r['review_a']['source_check'] is None and r['review_b']['interpretation'] is None and 'score' not in r for r in a['samples']))
        self.assertEqual(a['stratum_coverage'][0]['population'],10)
