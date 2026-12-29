"""The ledger fixture is temporary; no production ledger is written."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import look_ledger


class LookCapacityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original = look_ledger.LEDGER
        look_ledger.LEDGER = Path(self.tmp.name) / 'ledger.jsonl'

    def tearDown(self):
        look_ledger.LEDGER = self.original
        self.tmp.cleanup()

    def add(self, sample, n):
        for i in range(n):
            look_ledger.register_look(sample, 1, f'look-{i}', None, None, None)

    def test_two_existing_two_planned_rejected(self):
        self.add('A', 2)
        with self.assertRaises(ValueError):
            look_ledger.check_planned_looks({'A': 2})
        self.assertEqual(look_ledger.look_count('A'), 2)

    def test_two_existing_one_planned_allowed(self):
        self.add('A', 2)
        self.assertEqual(look_ledger.check_planned_looks({'A': 1}),
                         {'A': {'existing': 2, 'planned': 1, 'remaining': 1}})

    def test_closed_and_overrun(self):
        self.add('A', 3)
        self.assertTrue(look_ledger.is_closed('A'))
        with self.assertRaises(ValueError):
            look_ledger.check_planned_looks({'A': 1})
        look_ledger.register_look('A', 2, 'honest-overrun', None, None, None)
        self.assertEqual(look_ledger.look_count('A'), 4)

    def test_batch_rejects_if_any_sample_over_budget(self):
        self.add('A', 2)
        self.add('B', 1)
        with self.assertRaises(ValueError):
            look_ledger.check_planned_looks({'A': 2, 'B': 1})
        self.assertEqual(look_ledger.look_count('B'), 1)

    def test_invalid_plans(self):
        for plans in ({}, {'': 1}, {'A': 0}, {'A': -1}, {'A': True}, {'A': 1.5}, [], None):
            with self.subTest(plans=plans), self.assertRaises(ValueError):
                look_ledger.check_planned_looks(plans)

    def test_open_empty_and_exact_capacity(self):
        self.assertEqual(look_ledger.check_planned_looks({'A': 3})['A'],
                         {'existing': 0, 'planned': 3, 'remaining': 3})


if __name__ == '__main__':
    unittest.main()
