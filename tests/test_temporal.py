import unittest
from tracker.temporal import pairs_for
class TemporalTests(unittest.TestCase):
    def test_chronological_holdout(self):
        train,test=pairs_for([{'id':d} for d in ['2024-12-16','2025-01-28','2025-06-05','2025-10-08','2025-12-19','2026-04-09']])
        self.assertEqual(len(train),4)
        self.assertEqual(test,('2025-12-19','2026-04-09'))
        self.assertTrue(all(b<=test[0] for a,b in train))
    def test_insufficient_releases(self):
        with self.assertRaises(ValueError):pairs_for([{'id':'2025-01-01'}])
    def test_unsorted_releases(self):
        with self.assertRaises(ValueError):pairs_for([{'id':d} for d in ['2025-01-01','2024-01-01','2026-01-01','2026-02-01']])
