"""NFL SPREAD/TOTAL legs whose only probability is the 0.5 'unknown_neutral' placeholder must be MISSING in every
ticket-building path. Real pick_log rows: real_pick_log_nfl_placeholder_rows.csv (50 rows, master.db ro extract).
Run:  python3 -m unittest research.issues_bot.nfl_placeholder_audit.test_placeholder_missing -v
Patched check (engine fix not yet applied in the repo): OVERLAY=research/issues_bot/nfl_placeholder_audit/overlay_patched_engine python3 -m unittest ... """
import os, sys, math, unittest, importlib.util, json
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[3]; HERE = Path(__file__).parent
sys.path.insert(0, str(ROOT))
OV = os.environ.get('OVERLAY')
if OV:
    for name, rel in (('engine.leg_floor', 'engine/leg_floor.py'), ('engine.parlay_rules', 'engine/parlay_rules.py')):
        spec = importlib.util.spec_from_file_location(name, Path(OV) / rel); m = importlib.util.module_from_spec(spec)
        sys.modules[name] = m; spec.loader.exec_module(m)
import picks
from engine import leg_floor, parlay_rules
ROWS = pd.read_csv(HERE / 'real_pick_log_nfl_placeholder_rows.csv')


def legs():  # shaped like app_picks.candidates() game-line legs
    return [dict(id='q%d' % r['id'], event_id=str(r['event_id']), league='nfl', player=None, market=r['market'], selection=r['selection'],
                 line=r['line'], book='Kalshi', ask=r['venue_price'], p_model=None, p_market=None, game=str(r['event_id']))
            for r in ROWS.to_dict('records')]


class RealRowsArePlaceholders(unittest.TestCase):
    def test_fixture_is_the_placeholder(self):
        self.assertEqual(len(ROWS), 50); self.assertEqual(set(ROWS.market), {'SPREAD', 'TOTAL'})
        self.assertTrue((ROWS.blended_prob == 0.5).all() and ROWS.model_prob.isna().all() and ROWS.fair_prob.isna().all())
        ranked = picks.rank_legs(legs())
        self.assertEqual({l['source'] for l in ranked}, {'unknown_neutral'}); self.assertEqual({l['p'] for l in ranked}, {0.5})


class EnginePathsTreatPlaceholderAsMissing(unittest.TestCase):
    """Fails on unpatched engine/ (see unknown_neutral_missing.patch); passes with it."""
    def setUp(self): self.ranked = picks.rank_legs(legs())

    def test_parlay_rules_model_probability_none(self):
        self.assertTrue(all(parlay_rules.model_probability(l) is None for l in self.ranked))

    def test_leg_floor_probability_none_even_if_p_is_copied_to_model_probability(self):  # engine/parlay.py:119 shape
        self.assertTrue(all(leg_floor.probability(dict(l, model_probability=l['p'])) is None for l in self.ranked))

    def test_check_slip_missing_even_with_allow_longshot(self):
        for kw in ({}, {'allow_longshot': True}):
            for shape in (lambda l: l, lambda l: dict(l, model_probability=parlay_rules.model_probability(l)), lambda l: dict(l, model_probability=l['p'])):
                v = leg_floor.check_slip([shape(l) for l in self.ranked], 'kalshi', **kw)
                self.assertEqual({x['reason'] for x in v}, {'missing_or_invalid_model_probability'}, (kw,))
                self.assertEqual(len(v), len(self.ranked))

    def test_real_model_p_still_passes(self):  # guard must not break legs that DO have a probability
        ok = dict(self.ranked[0], source='blended', p=0.72, p_model=0.72)
        self.assertEqual(leg_floor.check_slip([dict(ok, model_probability=parlay_rules.model_probability(ok))], 'kalshi'), [])


class AlreadyExcluded(unittest.TestCase):
    def test_nfl_pool_skips_spread_and_total(self):  # scripts/nfl_pool.py:84-86 (`else: continue`)
        from scripts.nfl_pool import build_pool
        mk = lambda ser, tk: dict(status='active', event_ticker=f'{ser}-26DEC14NYJSEA', ticker=tk, yes_ask_dollars='0.60', no_ask_dollars='0.42',
                                  yes_bid_dollars='0.58', no_bid_dollars='0.40', floor_strike=45.5, yes_sub_title='x')
        pred = dict(players={}); games = [dict(league='NFL', away_abbr='NYJ', home_abbr='SEA', p_home_win=.5)]
        rows = build_pool([mk('KXNFLSPREAD', 'KXNFLSPREAD-26DEC14NYJSEA-SEA7'), mk('KXNFLTOTAL', 'KXNFLTOTAL-26DEC14NYJSEA-45')], pred, games, ('yes', 'no'))
        self.assertEqual(rows, [])

    def test_daily_top50_junk(self):  # daily_top50.py:85
        import daily_top50
        for r in ROWS.to_dict('records'):
            r = {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in r.items()}
            self.assertEqual(daily_top50.junk(r), 'missing model or market probability')

    def test_top_lists_price_game_unpriced(self):  # top_lists.py:169-176
        import top_lists
        for r in ROWS.to_dict('records'):
            r = {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in r.items()}
            r.setdefault('book_prices_json', '[]'); r['n_books'] = 0
            p, src, why = top_lists.price_game(r)
            self.assertIsNone(p, why)


if __name__ == '__main__':
    unittest.main()
