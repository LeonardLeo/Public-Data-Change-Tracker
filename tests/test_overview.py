import unittest
import sqlite3
from tracker.core import SCHEMA, compare
from tracker.overview import build_overview,magnitude

class OverviewTests(unittest.TestCase):
    def test_numeric_denominator_and_missing(self):
        db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row;db.executescript(SCHEMA)
        db.executemany('INSERT INTO releases VALUES (?,?,?,?)',[('2025-01-01','a','a','fixture'),('2025-02-01','b','b','fixture')])
        db.executemany('INSERT INTO observations VALUES (?,?,?,?,?)',[
            ('2025-01-01','AAA','I',2020,'1'),('2025-02-01','AAA','I',2020,'2'),
            ('2025-01-01','BBB','I',2021,'3'),('2025-02-01','BBB','I',2021,'3'),
            ('2025-01-01','CCC','I',2022,None),('2025-02-01','CCC','I',2022,'5')])
        result=compare(db,'2025-01-01','2025-02-01')
        o=build_overview(db,'2025-01-01','2025-02-01',result['changes'])
        self.assertEqual(o['cells'][0],dict(indicator='I',decade=2020,revised=1,comparable=2,rate=.5))
        self.assertEqual(sum(o['indicators'][0]['distribution'].values()),1)
        db.close()
    def test_zero_and_sign(self):
        self.assertEqual(magnitude('0','0'),0)
        self.assertEqual(magnitude('-1','1'),2)
