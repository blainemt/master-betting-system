"""Failure tests for paper sampling, native strikes and exact saved-input replay."""
from copy import deepcopy
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from research.megaparlay.forward import seal
from research.megaparlay.forward_panel import score_contract, recipe_for, replay
from research.megaparlay.forward_recipe import identity
from research.megaparlay.paper_scope import paper_rejection
from research.megaparlay.common import digest


ASOF = datetime(2026, 11, 5, 21, tzinfo=timezone.utc)


def fixture(kind='TOTAL', line=199.5):
    art = dict(sport='nba', version='test-only', center=[0.]*8, scale=[1.]*8,
        coef=[[110., 100.]]+[[0., 0.]]*8, residual_pairs=[[-5., 0.], [5., 2.], [0., 0.]],
        training_cutoff='2024-01-01', calibration_cutoff='2025-01-01',
        calibrators={k: [1., 0.] for k in ('ML', 'SPREAD', 'TOTAL', 'TEAM_TOTAL')})
    g = dict(event_id='1', home='BOS', away='NYK', home_name='Boston Celtics',
        away_name='New York Knicks', game='NYK @ BOS', start_utc='2026-11-07T01:00:00Z')
    suffix = {'TOTAL': 'TOTAL', 'ML': 'GAME', 'SPREAD': 'SPREAD', 'TEAM_TOTAL': 'TEAMTOTAL'}[kind]
    m = dict(ticker='KXNBA'+suffix+'-26NOV06NYKBOS-BOS', event_ticker='KXNBA'+suffix+'-26NOV06NYKBOS',
        _sport='nba', floor_strike=None if kind == 'ML' else line, strike_type='greater',
        yes_sub_title='Boston Celtics' if kind != 'TOTAL' else 'Over', yes_ask_dollars='.74',
        yes_ask_size_fp='3', status='active', _capture_utc='2026-11-05T20:59:00Z', _combo_rules={})
    f = dict(gid='1', date='2026-11-06', season=2026, home='BOS', away='NYK',
        x=[0.]*8, features_asof='2026-11-04', home_score=None, away_score=None)
    return m, g, f, art


def scored(kind='TOTAL', line=199.5):
    m, g, f, art = fixture(kind, line)
    rec = recipe_for('nba', art, {'implementation.py': 'frozen'})
    rid = identity(rec)
    row = score_contract(m, g, f, art, rid, '2026-11-05T20:58:00Z', 'snapshot', '2026-11-05T20:59:30Z')
    return row, rec


def panel_fixture(base, price='.74'):
    """One full native input snapshot, without network or production writes."""
    from models.sport_priors.team_scores import panel
    from research.megaparlay.forward_panel import PROTOCOL
    def save(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        with (gzip.open(path, 'wt') if path.suffix == '.gz' else path.open('w')) as f:
            json.dump(value, f)
    m, g, _, art = fixture()
    m['yes_ask_dollars'] = price
    histories = dict(nba=[], nhl=[])
    save(base/'history.json.gz', histories)
    f = panel([dict(gid='1', date='2026-11-06', season=2026, home='BOS', away='NYK',
                    home_score=None, away_score=None)], 'nba')[0]
    rec = recipe_for('nba', art, {'implementation.py': 'frozen'})
    rid = identity(rec)
    row = score_contract(m, g, f, art, rid, '2026-11-05T20:58:00Z',
                         digest(base/'history.json.gz'), '2026-11-05T20:59:30Z')
    event = dict(id='1', date=g['start_utc'], season=dict(year=2027), status=dict(type=dict(state='pre')),
        competitions=[dict(competitors=[dict(homeAway=side, team=dict(id=side, abbreviation=g[side],
            displayName=g[side+'_name'])) for side in ('home', 'away')])])
    for sport, events in [('nba', [event]), ('nhl', [])]:
        save(base/f'capture/espn_{sport}_2026-11-06.json.gz', dict(payload=dict(events=events)))
    save(base/'capture/markets.json.gz', [m])
    save(base/'recipes.json', {rid: rec})
    save(base/'scored.json.gz', [row])
    save(base/'score_rejections.json', [])
    save(base/'input_receipt.json', dict(observed_at=row['input_observed_at'], inputs_sha256={
        'history.json.gz': digest(base/'history.json.gz')}))
    selected, rejected, n = seal([row], ASOF, None)
    for r in selected:
        r['score_selection'] = row['score_selection']
        r['kind'] = row['kind']
    save(base/'forecasts.json', selected)
    files = ('history.json.gz', 'capture/markets.json.gz', 'recipes.json', 'scored.json.gz',
             'score_rejections.json', 'input_receipt.json')
    protocol = dict(policies=['maximum_probability', 'maximum_log_edge'], forecasts=len(selected),
        independent_games=int(bool(selected)), candidate_rows=n, rejections=dict(rejected), date=['2026-11-06'],
        sealed_at='2026-11-05T21:00:01Z', decision_asof=ASOF.isoformat(),
        artifacts={str(base/p): digest(base/p) for p in files},
        implementation_sha256={}, protocol_sha256=digest(PROTOCOL))
    save(base/'protocol.json', protocol)
    save(base/'lock.json', dict(locked_at='2026-11-05T21:00:02Z',
        sha256={n: digest(base/n) for n in ('protocol.json', 'forecasts.json')}))
    return save


class PanelTest(unittest.TestCase):
    def test_paper_sampling_is_independent_of_operational_registry(self):
        row, _ = scored()
        with patch('research.megaparlay.build.admissible', side_effect=AssertionError('operational gate called')):
            rows, _, n = seal([row], ASOF, '2026-11-06')
        self.assertEqual(n, 1)
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r['paper_only'] and not r['certified'] and r['stake_dollars'] == 0 for r in rows))
        from research.megaparlay.build import admissible
        self.assertTrue(admissible(row, ASOF).startswith('shared_registry:'))

    def test_actual_saved_features_reproduce_raw_and_calibrated_probabilities(self):
        for kind, line in [('TOTAL', 199.5), ('ML', None), ('SPREAD', 3.5), ('TEAM_TOTAL', 99.5)]:
            row, rec = scored(kind, line)
            self.assertEqual(replay([row], {identity(rec): rec})['max_absolute_probability_error'], 0)
            bad = dict(row, p=row['p']-.01)
            with self.assertRaisesRegex(ValueError, 'do not reproduce'):
                replay([bad], {identity(rec): rec})
            changed = deepcopy(rec); changed['fitted_parameters']['coef'][0][0] += 1
            with self.assertRaisesRegex(ValueError, 'Recipe identity'):
                replay([row], {identity(rec): changed})

    def test_integer_and_nonnative_strikes_never_become_binary_forecasts(self):
        for value in (200, float('nan'), None, 'bad'):
            m, g, f, art = fixture(line=value)
            with self.assertRaises(ValueError):
                score_contract(m, g, f, art, 'recipe', 'time', 'hash', 'time')
        m, g, f, art = fixture()
        with self.assertRaisesRegex(ValueError, 'greater_half_integer'):
            score_contract(dict(m, strike_type='less'), g, f, art, 'recipe', 'time', 'hash', 'time')
        m, g, f, art = fixture('ML')
        with self.assertRaisesRegex(ValueError, 'numeric_strike'):
            score_contract(dict(m, floor_strike=0), g, f, art, 'recipe', 'time', 'hash', 'time')

    def test_outcomes_cannot_change_selection_and_copies_are_not_extra_games(self):
        a, _ = scored()
        b = dict(a, ticker=a['ticker']+'-other', p=.86, price=.72, result='win', y=1)
        rows, _, _ = seal([dict(a, result='loss', y=0), b], ASOF, None)
        changed, _, _ = seal([dict(a, result='win', y=1), dict(b, result='loss', y=0)], ASOF, None)
        self.assertEqual(rows, changed)
        self.assertEqual(len({r['game_id'] for r in rows}), 1)
        self.assertTrue(all('y' not in r and r['result'] is None for r in rows))

    def test_future_clock_no_depth_bad_numbers_and_disagreement_fail(self):
        row, _ = scored()
        self.assertIsNone(paper_rejection(row, ASOF, '2026-11-06'))
        for change, reason in [({'price': float('nan')}, 'invalid_numbers'),
            ({'ask_size': float('nan')}, 'inactive_or_no_depth'),
            ({'captured_at': '2026-11-05T21:01:00Z'}, 'stale_or_future_quote'),
            ({'model_generated': '2026-11-05T21:01:00Z'}, 'missing_or_future_locked_forecast'),
            ({'price': .1}, 'model_market_disagreement')]:
            self.assertEqual(paper_rejection(dict(row, **change), ASOF), reason)

    def test_complete_panel_rebuilds_history_features_native_lines_and_choices(self):
        from research.megaparlay.review_panel import verify
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            panel_fixture(base)
            rows, result = verify(base)
            self.assertEqual(len(rows), 2)
            self.assertEqual(result['physical_games'], 1)
            self.assertEqual(result['scored_replay']['max_absolute_probability_error'], 0)

    def test_empty_panel_remains_auditable_and_never_becomes_a_success(self):
        from research.megaparlay.review_panel import verify
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            panel_fixture(base, price='.99')
            rows, result = verify(base)
            self.assertEqual(rows, [])
            self.assertEqual(result['physical_games'], 0)
            self.assertEqual(result['scored_replay']['rows'], 1)

    def test_forecast_bytes_and_source_snapshot_changes_are_rejected(self):
        from research.megaparlay.review_panel import verify
        for name in ('forecasts.json', 'history.json.gz'):
            with tempfile.TemporaryDirectory() as temp:
                base = Path(temp)
                save = panel_fixture(base)
                save(base/name, [])
                with self.assertRaises(ValueError):
                    verify(base)

    def test_arithmetic_replay_alone_cannot_hide_an_invented_feature_vector(self):
        from research.megaparlay.review_panel import verify
        from research.megaparlay.common import read
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            save = panel_fixture(base)
            rows = read(base/'scored.json.gz')
            # Toy coefficients ignore x[0], so raw/calibrated arithmetic still
            # reproduces. Independent feature reconstruction must catch it.
            rows[0]['feature_snapshot']['x'][0] = -999
            save(base/'scored.json.gz', rows)
            protocol = read(base/'protocol.json')
            protocol['artifacts'][str(base/'scored.json.gz')] = digest(base/'scored.json.gz')
            save(base/'protocol.json', protocol)
            lock = read(base/'lock.json')
            lock['sha256']['protocol.json'] = digest(base/'protocol.json')
            save(base/'lock.json', lock)
            with self.assertRaisesRegex(ValueError, 'Feature vector'):
                verify(base)


if __name__ == '__main__':
    unittest.main()
