import unittest
from tracker.contextual import Context
def row(year=2020,old='100',new='110',economy='NGA'):
    return dict(economy=economy,indicator='I',year=year,old=old,new=new,status='revised')
class ContextTests(unittest.TestCase):
    def test_empty_history(self):
        f=Context().features(row(),2025)
        self.assertEqual(f['prior_key_count'],0)
        self.assertEqual(f['key_direction_disagreement'],0)
    def test_direction_reversal(self):
        c=Context();c.update([row()],2025)
        self.assertEqual(c.features(row(new='90'),2026)['key_direction_disagreement'],1)
        self.assertEqual(c.features(row(),2026)['key_direction_disagreement'],0)
    def test_neighbor_not_other_economy(self):
        c=Context();c.update([row(year=2019),row(economy='GBR')],2025)
        f=c.features(row(new='90'),2026)
        self.assertEqual(f['prior_key_count'],0)
        self.assertEqual(f['prior_neighbor_count'],1)
        self.assertEqual(f['neighbor_direction_disagreement'],1)
    def test_scoring_does_not_mutate_context(self):
        c=Context();c.update([row()],2025)
        c.features(row(new='90'),2026)
        self.assertEqual(c.features(row(),2026)['prior_key_count'],1)
