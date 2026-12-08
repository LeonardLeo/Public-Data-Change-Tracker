import json
import unittest
from decimal import Decimal
from tracker.uncertainty import interval,relation,contains
def notes(*values):return json.dumps([{'description':v} for v in values])
class IntervalTests(unittest.TestCase):
    def test_numeric_bounds(self):
        a,status=interval(notes('Uncertainty bound is 69.8 - 75.1'))
        self.assertEqual(status,'parsed')
        self.assertEqual(a,(Decimal('69.8'),Decimal('75.1')))
        self.assertTrue(contains(a,'72.4'));self.assertFalse(contains(a,'80'))
        self.assertIsNone(contains(a,None))
    def test_negative_and_malformed(self):
        self.assertEqual(interval(notes('Uncertainty bound is -2 - -1'))[0],(Decimal('-2'),Decimal('-1')))
        self.assertEqual(interval(notes('Uncertainty bound is 5 - 2'))[1],'unsupported')
        self.assertEqual(interval(notes('Uncertainty bound is unknown'))[1],'unsupported')
    def test_multiple_and_unrelated(self):
        self.assertEqual(interval(notes('Other source note'))[1],'absent')
        self.assertEqual(interval(notes('Uncertainty bound is 1 - 2','Uncertainty bound is 2 - 3'))[1],'ambiguous')
    def test_interval_relations(self):
        a=(Decimal('1'),Decimal('2'));b=(Decimal('2'),Decimal('3'));c=(Decimal('3'),Decimal('4'))
        self.assertEqual(relation(a,b),'overlapping bounds')
        self.assertEqual(relation(a,c),'disjoint bounds')
        self.assertEqual(relation(None,a),'bound added')
        self.assertEqual(relation(a,None),'bound removed')
        self.assertEqual(relation(a,a),'unchanged bounds')
