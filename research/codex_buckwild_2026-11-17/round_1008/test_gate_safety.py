"""In-memory invented outcomes only; never reads any actual paper archives."""
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import paper_gate_reliability as gate

ROOT = Path('/fabricated/round1008/days')
DAY = ROOT / '2026-11-15'
GRADE = DAY / 'leg_grades_fixture.json.gz'
CANDIDATES = DAY / 'candidates.json.gz'
TICKERS = ['KXNBAPTS-26NOV15NYKBOSPLAYERA-20', 'KXNBAPTS-26NOV15NYKBOSPLAYERB-20']

class GateSafety(unittest.TestCase):
    def run_case(self, ids, candidates_exist=True, pass_gate=True):
        outcomes = ['win', 'loss']
        grades = [dict(ticker=t, side='yes', grade=y, model_p=.7, ask=.4, league='nba')
                  for t, y in zip(TICKERS, outcomes)]
        candidates = {'candidates_included': [dict(ticker=t, side='yes', event_id=e)
                      for t, e in zip(TICKERS, ids) if e is not None]}
        def read(path):
            if path == GRADE: return grades
            if path == CANDIDATES and candidates_exist: return candidates
            raise AssertionError(f'unexpected payload {path}')
        def is_file(path):
            return path == GRADE or (candidates_exist and path == CANDIDATES)
        with patch.object(gate, '_has_symlink', return_value=False), \
             patch.object(Path, 'is_dir', return_value=True), \
             patch.object(Path, 'is_symlink', return_value=False), \
             patch.object(Path, 'is_file', is_file), \
             patch.object(Path, 'iterdir', return_value=iter([DAY])), \
             patch.object(Path, 'glob', return_value=[GRADE]), \
             patch.object(gate, '_read', side_effect=read), \
             patch('engine.alt_ladder.cal_prob', return_value=.7 if pass_gate else .4), \
             patch('research.live_snipe.preplacement_check.kalshi_taker_fee', return_value=.02):
            return gate.paper_gate_table(ROOT, {'synthetic': True}, draws=20)

    def test_unknown_game_identity_never_generates_interval(self):
        for ids in ([None,None], ['A','B'], ['game','game'], ['a','b']):
            with self.subTest(ids=ids):
                result = self.run_case(ids)
                for row in result['rows']:
                    self.assertIsNone(row['games'])
                    self.assertIsNone(row['ev_ci95'])
                    self.assertEqual((row['n'],row['wins']), (2,1))
                    self.assertAlmostEqual(row['hit'], .5)
                    self.assertAlmostEqual(row['cost_dollars'], .84)
                    self.assertAlmostEqual(row['net_dollars'], .16)
                    self.assertAlmostEqual(row['roi'], .16/.84)
                    self.assertAlmostEqual(row['ev_per_contract'], .08)
                self.assertIn('game identity unverified', result['method'])

    def test_missing_candidates_and_empty_pass(self):
        result = self.run_case([None,None], candidates_exist=False, pass_gate=False)
        self.assertEqual(result['exclusions']['missing_candidate_event_id'],2)
        row = next(x for x in result['rows'] if x['selection'] == 'pass')
        self.assertEqual((row['n'],row['wins']),(0,0))
        self.assertIsNone(row['games'])
        self.assertIsNone(row['ev_ci95'])
        self.assertIsNone(row['roi'])

if __name__ == '__main__': unittest.main()
