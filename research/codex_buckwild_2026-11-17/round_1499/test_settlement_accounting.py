import unittest
from settlement_accounting import classify_selected


class AccountingTest(unittest.TestCase):
    def test_preserves_selection_and_records_exclusions(self):
        rows = [dict(game_id='1', family='winner', ticker='A', side='NO'),
                dict(game_id='2', family='spread', ticker='B', side='YES'),
                dict(game_id='3', family='total', ticker='C', side='YES')]
        records = {('1', 'A'): dict(status='binary', yes_outcome=0, evidence='s1'),
                   ('2', 'B'): dict(status='void', evidence='s2'),
                   ('3', 'C'): dict(status='push', evidence='s3')}
        out = classify_selected(rows, records)
        self.assertEqual(out['graded'][0]['outcome'], 1)
        self.assertEqual(out['counts'], dict(selected=3, binary=1, void=1, push=1))
        self.assertEqual([x['ticker'] for x in out['excluded']], ['B', 'C'])

    def test_missing_or_conflicting_records_stop(self):
        rows = [dict(game_id='1', family='winner', ticker='A', side='YES')]
        for records in ({}, {('1', 'A'): dict(status='pending', evidence='s')},
                        {('1', 'A'): dict(status='binary', yes_outcome=True, evidence='s')},
                        {('1', 'A'): dict(status='void', yes_outcome=1, evidence='s')},
                        {('1', 'A'): dict(status='binary', yes_outcome=1, evidence='')}):
            with self.subTest(records=records), self.assertRaises(ValueError):
                classify_selected(rows, records)
        with self.assertRaises(ValueError):
            classify_selected(rows * 2, {('1', 'A'): dict(status='binary', yes_outcome=1, evidence='s')})


if __name__ == '__main__':
    unittest.main()
