import copy
import unittest

from stratified_scores import stratified_scores


def row(game, sport, market, clock, ignore, y, ask=None):
    x = dict(game=game, sport=sport, market=market, period=2, seconds=300,
             current=0, clock=clock, ignore=ignore, y=y)
    if ask is not None:
        x['ask'] = ask
    return x


class StratifiedTests(unittest.TestCase):
    def setUp(self):
        self.rows = [row('a', 'NBA', 'reb', .8, .6, 1, .7),
                     row('a', 'NBA', 'reb', .4, .3, 0),
                     row('b', 'NBA', 'reb', .5, .7, 1, .6),
                     row('c', 'NBA', 'pts', .2, .4, 0),
                     row('d', 'NFL', 'pass', .4, .6, 1, .5)]

    def test_groups_counts_and_matched_subsets(self):
        out = stratified_scores(self.rows)
        self.assertEqual([(s['sport'], s['market']) for s in out['strata']],
                         [('NBA', 'pts'), ('NBA', 'reb'), ('NFL', 'pass')])
        self.assertEqual((out['pooled']['all']['n'], out['pooled']['all']['n_games']), (5, 4))
        self.assertEqual((out['pooled']['matched_ask']['n'], out['pooled']['matched_ask']['n_games']), (3, 3))
        reb = out['strata'][1]
        self.assertEqual((reb['all']['n'], reb['all']['n_games']), (3, 2))
        self.assertEqual((reb['matched_ask']['n'], reb['matched_ask']['n_games']), (2, 2))
        self.assertIsNone(out['strata'][0]['matched_ask'])

    def test_independent_manual_brier(self):
        reb = stratified_scores(self.rows)['strata'][1]
        expected = ((.8-1)**2-(.6-1)**2 + .4**2-.3**2 + (.5-1)**2-(.7-1)**2)/3
        self.assertAlmostEqual(reb['all']['differences']['clock_minus_ignore']['brier'], expected)
        expected_matched = ((.8-1)**2-(.7-1)**2 + (.5-1)**2-(.6-1)**2)/2
        self.assertAlmostEqual(reb['matched_ask']['differences']['clock_minus_ask']['brier'], expected_matched)

    def test_intervals_determinism_and_single_game(self):
        a = stratified_scores(self.rows, bootstrap_draws=100, seed=23)
        self.assertEqual(a, stratified_scores(self.rows, bootstrap_draws=100, seed=23))
        self.assertIn('interval_95', a['pooled']['all'])
        self.assertIn('interval_95', a['strata'][1]['matched_ask'])
        self.assertNotIn('interval_95', a['strata'][2]['all'])
        self.assertNotIn('interval_95', a['strata'][2]['matched_ask'])

    def test_unpriced_and_all_priced(self):
        no = [{k: v for k, v in r.items() if k != 'ask'} for r in self.rows]
        self.assertIsNone(stratified_scores(no)['pooled']['matched_ask'])
        yes = [{**r, 'ask': .5} for r in no]
        out = stratified_scores(yes)
        self.assertEqual(out['pooled']['matched_ask']['n'], 5)
        self.assertEqual([s['matched_ask']['n'] for s in out['strata']], [1, 3, 1])

    def test_invalid_rows_and_options_rejected(self):
        for field, value in [('sport', 'NHL'), ('market', ''), ('ask', float('nan')),
                             ('y', True), ('seconds', 901), ('clock', 1.01), ('game', '')]:
            bad = copy.deepcopy(self.rows)
            bad[-1][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                stratified_scores(bad)
        for kwargs in ({'seed': True}, {'bootstrap_draws': -1}, {'bootstrap_draws': True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                stratified_scores(self.rows, **kwargs)
        with self.assertRaises(ValueError):
            stratified_scores([])

    def test_no_mutation(self):
        original = copy.deepcopy(self.rows)
        stratified_scores(self.rows, bootstrap_draws=20, seed=1)
        self.assertEqual(self.rows, original)


if __name__ == '__main__':
    unittest.main()
