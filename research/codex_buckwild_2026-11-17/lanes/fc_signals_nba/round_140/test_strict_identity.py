import sqlite3
import unittest
from strict_identity import exact_game_or_none

TIP = '2026-11-15T23:00:00Z'
A = ('other1', 'nba', 'BOS', 'NYK', TIP)
B = ('other2', 'nba', 'CHI', 'PHI', TIP)
E = ('correct', 'nba', 'BOS', 'PHI', TIP)

class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.db.execute('create table schedule(game_key text, sport text, away text, home text, tip_time text)')
    def tearDown(self):
        self.db.close()
    def add(self, *rows):
        self.db.executemany('insert into schedule values(?,?,?,?,?)', rows)
    def match(self):
        return exact_game_or_none(self.db, 'nba', TIP, 'BOS', 'PHI')
    def test_exact_match(self):
        self.add(A, E)
        self.assertEqual(self.match(), ('correct', TIP))
    def test_partial_match_rejected(self):
        self.add(A)
        self.assertIsNone(self.match())
    def test_partial_matches_never_order_dependent(self):
        for rows in ((A, B), (B, A)):
            self.db.execute('delete from schedule')
            self.add(*rows)
            self.assertIsNone(self.match())
    def test_multiple_exact_matches_rejected(self):
        self.add(E, ('other-exact', 'nba', 'BOS', 'PHI', TIP))
        self.assertIsNone(self.match())
    def test_invalid_and_late(self):
        self.add(('late', 'nba', 'BOS', 'PHI', '2026-11-16T01:00:00Z'))
        self.assertIsNone(self.match())
        self.assertIsNone(exact_game_or_none(self.db, 'nba', 'bad timestamp', 'BOS', 'PHI'))
        self.assertIsNone(exact_game_or_none(self.db, 'nba', TIP, 'BOS', 'BOS'))

if __name__ == '__main__':
    unittest.main(verbosity=2)
