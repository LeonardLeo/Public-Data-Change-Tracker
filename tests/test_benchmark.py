import unittest
from decimal import Decimal
from tracker.benchmark import inject
class BenchmarkTests(unittest.TestCase):
    def test_spike(self):
        row={'old':'10','new':'12'}
        self.assertEqual(Decimal(inject(row,Decimal('1'),1,'spike')['new']),32)
        self.assertEqual(row['new'],'12')
    def test_shift(self):
        self.assertEqual(inject({'old':'10','new':'12'},Decimal('1'),1,'decimal_shift')['new'],'120')
    def test_zero_shift(self):
        self.assertNotEqual(Decimal(inject({'old':'0','new':'0'},Decimal('1'),1,'decimal_shift')['new']),0)
