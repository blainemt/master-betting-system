"""Cross-build factor accounting and unvalidated sensitivity safeguards."""
import unittest
from joint_dependence import factor_exposure
import picks_view as pv


class JointDependenceTests(unittest.TestCase):
    def leg(self, **values):
        return dict(dict(id='a', league='nba', event_id='g', player='P', market='PROP:points', selection='over', line=20, p=.6, p_model=.6, playable=True), **values)

    def test_factor_stake_once_per_ticket_and_duplicate_names(self):
        a = self.leg()
        b = self.leg(id='b', market='PROP:rebounds')
        rows = factor_exposure([('Paper', [a, b]), ('Paper', [a, b])], 5)
        game = next(r for r in rows if r['kind'] == 'Game')
        self.assertEqual((game['legs'], game['count'], game['dollars'], game['share']), (4, 2, 10, 1))
        self.assertTrue(game['warning'])
        self.assertEqual(game['max_in_ticket'], 2)
        self.assertEqual(next(r for r in rows if r['kind'] == 'Player')['count'], 2)
        self.assertFalse(next(r for r in factor_exposure([('A', [a, b])], 0, 2) if r['kind']=='Game')['warning'])

    def test_missing_games_and_sport_namespaces(self):
        rows = factor_exposure([('A', [self.leg(event_id=None), self.leg(event_id=None, player='Q')])], 5)
        self.assertFalse(any(r['kind'] != 'Player' for r in rows))
        rows = factor_exposure([('A', [self.leg(), self.leg(league='nhl')])], 5)
        self.assertEqual(len([r for r in rows if r['kind']=='Game']), 2)
        self.assertEqual(pv.dependencies([self.leg(event_id=None), self.leg(event_id=None)]), [])

    def test_distinct_legs_shared_factors_and_escaped_feed(self):
        tickets = [('A', [self.leg(player='<script>', game_label='<img>')]), ('B', [self.leg(id='b', player='<script>', market='PROP:rebounds', game_label='<img>')])]
        html = pv.render_tickets(tickets, [], 5, max_game_legs=1)
        for expected in ('Paper factor concentration', 'WARNING:', '&lt;script&gt;', '&lt;img&gt;', 'UNVALIDATED', 'rho 0.20', 'rho 0.50', 'not a confidence interval'):
            self.assertIn(expected, html)
        self.assertNotIn('<script>', html)
        self.assertNotIn('<img>', html)

    def test_sensitivity_boundaries_and_repeatability(self):
        for p in (0., 1.):
            result = pv.sensitivity([self.leg(p=p, p_model=p)] , sims=100)
            self.assertTrue(all(v == p for v in result.values()))
        legs = [self.leg(), self.leg(id='b')]
        self.assertEqual(pv.sensitivity(legs, sims=100), pv.sensitivity(legs, sims=100))
        self.assertIsNone(pv.sensitivity([]))
