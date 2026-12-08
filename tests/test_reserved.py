import unittest
from tracker.reserved import EXPECTED,validate_result
class ReservedTests(unittest.TestCase):
    def test_incorrect_releases_fail_closed(self):
        with self.assertRaises(ValueError):validate_result({'releases':EXPECTED[:-1]})
    def test_wrong_pair_fail_closed(self):
        with self.assertRaises(ValueError):validate_result({'releases':EXPECTED,'test_pair':{'before':'2026-04-09','after':'2026-11-11'}})
    def test_training_leakage_fail_closed(self):
        with self.assertRaises(ValueError):validate_result({'releases':EXPECTED,'test_pair':{'before':'2026-10-08','after':'2026-11-11'},'training_pairs':[{'after':'2026-11-11'}]*7})
