import unittest
from select_new_finals import select_new_finals

class SelectNewFinals(unittest.TestCase):
    def setUp(self):
        self.priced = ['old', 'new', 'future']
        self.statuses = [{'game_id':'old','state':'post','completed':True},
                         {'game_id':'new','state':'post','completed':True}]

    def test_mixed_finals_excludes_prior_score(self):
        self.assertEqual(select_new_finals(self.priced, self.statuses, {'old'}), ['new'])

    def test_no_new_final_returns_empty(self):
        self.statuses[1].update(state='in', completed=False)
        self.assertEqual(select_new_finals(self.priced, self.statuses, {'old'}), [])

    def test_duplicate_and_unknown_id_rejected(self):
        with self.assertRaises(ValueError):
            select_new_finals(self.priced, self.statuses + [self.statuses[0]], {'old'})
        with self.assertRaises(ValueError):
            select_new_finals(self.priced, self.statuses + [{'game_id':'other','state':'post','completed':True}], {'old'})
        with self.assertRaises(ValueError):
            select_new_finals(self.priced + ['old'], self.statuses, {'old'})

    def test_ambiguous_status_rejected(self):
        for state, completed in [('post',False), ('in', True), ('post',1), ('unknown',False)]:
            with self.subTest(state=state, completed=completed), self.assertRaises(ValueError):
                select_new_finals(self.priced, [{'game_id':'new','state':state,'completed':completed}], {'old'})

    def test_missing_or_foreign_ledger_rejected(self):
        for scored in (None, ['old'], {'outside'}, {''}):
            with self.subTest(scored=scored), self.assertRaises(ValueError):
                select_new_finals(self.priced, self.statuses, scored)

if __name__ == '__main__':
    unittest.main(verbosity=2)
