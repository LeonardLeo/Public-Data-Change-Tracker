import unittest
from tracker.intelligence import feature_row
class FeatureTests(unittest.TestCase):
    def test_zero_baseline(self):
        r=feature_row(dict(status='revised',old='0',new='2',year=2000),2025)
        self.assertEqual(r['signed_symmetric_change'],2)
        self.assertEqual(r['zero_baseline'],1)
        self.assertEqual(r['observation_age'],25)
    def test_negative(self):
        r=feature_row(dict(status='revised',old='-2',new='-1',year=2020),2025)
        self.assertAlmostEqual(r['signed_symmetric_change'],2/3)
    def test_missing_not_scored(self):
        self.assertIsNone(feature_row(dict(status='value filled'),2025))
