"""Missing exposure must conserve TOI and only use strictly prior observations."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import sys

import pytest


@pytest.fixture
def nhl_split(monkeypatch):
    # NHL entrypoints use league-local imports named core/v3_common. Isolate
    # their feature module so this test cannot replace another sport's imports.
    core = SimpleNamespace(v1=SimpleNamespace(toi_min=lambda s: sum(float(v) / (60 ** i) for i, v in enumerate(s.split(':')))), load=lambda: ([], {}, {}))
    with monkeypatch.context() as patch:
        patch.setitem(sys.modules, 'core', core)
        patch.setitem(sys.modules, 'v3_common', SimpleNamespace(decay=None, eb=None, travel=None))
        path = Path(__file__).resolve().parents[1] / 'models/v2/nhl/v3_features.py'
        spec = importlib.util.spec_from_file_location('wave_e_nhl_split', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


def game(day, gid, pid=7, toi='20:00', position='C'):
    return dict(id=gid, gameDate=day,
                homeTeam=dict(abbrev='NJD', sog=30, score=2),
                awayTeam=dict(abbrev='VGK', sog=25, score=1),
                playerByGameStats=dict(
                    homeTeam=dict(forwards=[dict(playerId=pid, position=position, toi=toi, goals=0, assists=1, sog=2)]),
                    awayTeam=dict(forwards=[])))


def update(state, day, gid, split=None, **kwargs):
    stats = {} if split is None else {(gid, kwargs.get('pid', 7)): split}
    state.update(game(day, gid, **kwargs), stats, {})


def test_preserves_observed_zero_pp_and_complete_record(nhl_split):
    state = nhl_split.State(split_toi=True)
    update(state, '2026-10-20', 2026020001, dict(evTimeOnIce=1200, ppTimeOnIce=0, shTimeOnIce=0))
    row = state.ph[7][-1]
    assert (row['es'], row['pp'], row['sh']) == (20, 0, 0)
    assert row['split_toi_fallback'] is False


def test_daily_history_only_preserves_state_and_cutoff(nhl_split, monkeypatch):
    games = [game('2026-10-20', 2026020001), game('2026-10-22', 2026020002),
             game('2026-11-05', 2026020003)]
    monkeypatch.setattr(nhl_split.core, 'load', lambda: (games, {}, {}))
    monkeypatch.setattr(nhl_split.State, 'make', lambda *a, **k: ({}, '1900-01-01'))
    panel, full = nhl_split.build3(until='2026-11-05', split_toi=True)
    empty, lean = nhl_split.build3(until='2026-11-05', split_toi=True, history_only=True)
    assert len(panel) == 2 and empty.empty
    assert dict(full.ph) == dict(lean.ph)
    assert dict(full.th) == dict(lean.th)
    assert dict(full.pos) == dict(lean.pos)
    assert dict(full.incumbent.ph) == dict(lean.incumbent.ph)
    assert all(r['date'] < '2026-11-05' for h in lean.ph.values() for r in h)


def test_own_prior_shares_conserve_exposure(nhl_split):
    state = nhl_split.State(split_toi=True)
    update(state, '2026-10-20', 2026020001, dict(evTimeOnIce=900, ppTimeOnIce=240, shTimeOnIce=60))
    update(state, '2026-10-22', 2026020002, toi='10:00')
    row = state.ph[7][-1]
    assert (row['es'], row['pp'], row['sh']) == pytest.approx((7.5, 2, .5))
    assert sum(row[k] for k in ('es', 'pp', 'sh')) == pytest.approx(row['toi'])
    assert row['split_toi_fallback_source'] == 'player_prior'


@pytest.mark.parametrize('record', [dict(ppTimeOnIce=120), dict(evTimeOnIce=None, ppTimeOnIce=0, shTimeOnIce=0), dict(evTimeOnIce=float('nan'), ppTimeOnIce=0, shTimeOnIce=0), dict(evTimeOnIce=0, ppTimeOnIce=0, shTimeOnIce=0), dict(evTimeOnIce=-60, ppTimeOnIce=120, shTimeOnIce=0)])
def test_partial_null_nonfinite_and_impossible_splits_are_unknown(nhl_split, record):
    state = nhl_split.State(split_toi=True)
    update(state, '2026-10-22', 2026020002, record)
    row = state.ph[7][-1]
    assert row['split_toi_fallback'] is True
    assert sum(row[k] for k in ('es', 'pp', 'sh')) == pytest.approx(20)


def test_position_prior_excludes_same_day_and_imputed_rows(nhl_split):
    state = nhl_split.State(split_toi=True)
    update(state, '2026-10-20', 2026020001, dict(evTimeOnIce=600, ppTimeOnIce=600, shTimeOnIce=0), pid=10)
    update(state, '2026-10-22', 2026020002, dict(evTimeOnIce=1200, ppTimeOnIce=0, shTimeOnIce=0), pid=11)
    update(state, '2026-10-22', 2026020003, pid=12)
    row = state.ph[12][-1]
    assert row['split_toi_fallback_source'] == 'position_prior'
    assert (row['es'], row['pp'], row['sh']) == pytest.approx((10, 10, 0))
    assert len(state.split_observed['F']) == 2


def test_defense_uses_defense_prior(nhl_split):
    state = nhl_split.State(split_toi=True)
    update(state, '2026-10-20', 2026020001, dict(evTimeOnIce=600, ppTimeOnIce=600, shTimeOnIce=0), pid=10)
    update(state, '2026-10-20', 2026020002, dict(evTimeOnIce=1080, ppTimeOnIce=0, shTimeOnIce=120), pid=11, position='D')
    update(state, '2026-10-22', 2026020003, pid=12, position='D')
    row = state.ph[12][-1]
    assert row['split_toi_fallback_source'] == 'position_prior'
    assert (row['es'], row['pp'], row['sh']) == pytest.approx((18, 0, 2))


def test_future_and_same_date_personal_history_cannot_leak(nhl_split):
    state = nhl_split.State(split_toi=True)
    update(state, '2026-10-23', 2026020001, dict(evTimeOnIce=0, ppTimeOnIce=1200, shTimeOnIce=0))
    update(state, '2026-10-22', 2026020002)
    row = state.ph[7][-1]
    assert row['split_toi_fallback_source'] == 'cold_start_prior'
    assert row['es'] > row['pp']


def test_release_date_kill_switch_and_incumbent_default(nhl_split, monkeypatch):
    monkeypatch.setenv('NHL_SPLIT_TOI_FALLBACK', '1')
    assert nhl_split.split_policy.PROMOTED is True
    monkeypatch.setattr(nhl_split.split_policy, 'PROMOTED', False)
    assert nhl_split.split_toi_live('2026-10-31') is False
    monkeypatch.setattr(nhl_split.split_policy, 'PROMOTED', True)
    assert nhl_split.split_toi_live('2026-10-30') is False
    assert nhl_split.split_toi_live(None) is False
    monkeypatch.delenv('NHL_SPLIT_TOI_FALLBACK')
    assert nhl_split.split_toi_live('2026-10-31') is True
    assert nhl_split.build3(until='2026-10-31')[1].split_toi is True
    assert nhl_split.build3(until='2026-10-30')[1].split_toi is False
    assert nhl_split.build3()[1].split_toi is False
    monkeypatch.setenv('NHL_SPLIT_TOI_FALLBACK', '0')
    assert nhl_split.split_toi_live('2026-10-31') is False
    _, state = nhl_split.build3(until='2026-10-31')
    assert state.split_toi is False
    incumbent = nhl_split.State()
    update(incumbent, '2026-10-22', 2026020001)
    assert sum(incumbent.ph[7][-1][k] for k in ('es', 'pp', 'sh')) == 0


def test_shadow_keeps_original_exposure_for_identical_boxes(nhl_split):
    state = nhl_split.State(split_toi=True)
    update(state, '2026-10-20', 2026020001, dict(evTimeOnIce=900, ppTimeOnIce=240, shTimeOnIce=60))
    update(state, '2026-10-22', 2026020002)
    assert state.ph[7][-1]['es'] == 15
    before = state.incumbent.ph[7][-1]
    assert (before['es'], before['pp'], before['sh']) == (0, 0, 0)
    assert state.incumbent.incumbent is None
    assert len(state.incumbent.ph[7]) == len(state.ph[7])


def test_runtime_switch_selects_incumbent_even_with_warm_cache(tmp_path, monkeypatch):
    import json
    from models.v2 import runtime
    from models import nhl_split_toi
    monkeypatch.setattr(runtime, 'PRED', str(tmp_path))
    monkeypatch.setattr(nhl_split_toi, 'PROMOTED', True)
    baseline = dict(mean=.3, pmf=[.7, .2, .1], family='v3_glm')
    market = dict(mean=.6, pmf=[.5, .3, .2], family='v3_glm', split_toi_repaired=True, model_incumbent=baseline)
    data = dict(date='2026-10-31', players={'anthony mantha': dict(markets={'player_points': market})})
    (tmp_path / 'nhl_2026-10-31.json').write_text(json.dumps(data))
    monkeypatch.delenv('NHL_SPLIT_TOI_FALLBACK', raising=False)
    p = runtime.probabilities('nhl', '2026-10-31', 'Anthony Mantha', 'player_points', .5)
    assert p['under'] == .5
    assert p['model_incumbent']['under'] == .7
    assert runtime.mean('nhl', '2026-10-31', 'Anthony Mantha', 'player_points') == .6
    # Integer under is P(X < 1), independent of the push mass P(X = 1).
    p = runtime.probabilities('nhl', '2026-10-31', 'Anthony Mantha', 'player_points', 1)
    assert p['under'] == .5 and p['push'] == .3
    assert p['model_incumbent']['under'] == .7 and p['model_incumbent']['push'] == .2
    monkeypatch.setenv('NHL_SPLIT_TOI_FALLBACK', '0')
    assert runtime.probabilities('nhl', '2026-10-31', 'Anthony Mantha', 'player_points', .5)['under'] == .7
    assert runtime.p_over('nhl', '2026-10-31', 'Anthony Mantha', 'player_points', .5) == pytest.approx(.3)
    assert runtime.mean('nhl', '2026-10-31', 'Anthony Mantha', 'player_points') == .3
    # Re-enabling reads the original cached candidate: the cache was not mutated.
    monkeypatch.setenv('NHL_SPLIT_TOI_FALLBACK', '1')
    assert runtime.mean('nhl', '2026-10-31', 'Anthony Mantha', 'player_points') == .6
    assert nhl_split_toi.prediction_view('nhl', '2026-10-30', data)['players']['anthony mantha']['markets']['player_points'] == baseline
    assert nhl_split_toi.prediction_view('nba', '2026-10-31', data) is data


def test_top_lists_retains_same_side_incumbent_without_changing_old_payloads(monkeypatch):
    import top_lists
    from models.v2 import runtime
    from engine import projection_guard
    monkeypatch.setattr(projection_guard, 'enabled', lambda day: False)
    market = dict(mean=.6, pmf=[.5, .3, .2], family='v3_glm', split_toi_repaired=True,
                  model_incumbent=dict(mean=.3, pmf=[.7, .2, .1]))
    data = dict(generated='2026-10-30T23:00:00+00:00', model_version='test', players={
        'anthony mantha': dict(team='NJD', markets={'player_points': market})})
    monkeypatch.setattr(runtime, '_load', lambda league, date: data)
    row = dict(player='Anthony Mantha', market='PROP:player_points', selection='under', line=.5, league='nhl')
    result = top_lists.model_prob(row, '2026-10-31')
    assert result['prob'] == .5
    assert result['model_incumbent'] == .7
    assert result['incumbent_projection']['prob'] == .7
    market.pop('split_toi_repaired')
    market.pop('model_incumbent')
    result = top_lists.model_prob(row, '2026-10-31')
    assert result['prob'] == result['model_incumbent'] == .5
    assert 'incumbent_projection' not in result


class _DailyToyDistribution:
    def export(self, mu):
        return dict(mean=mu, pmf=[1 - mu, mu])


class _DailyToyModel:
    train_max_date = '2026-10-19'
    dist = _DailyToyDistribution()

    def mean(self, frame):
        return frame['chain'].to_numpy(float)


@pytest.mark.parametrize('day,switch,repaired', [('2026-10-30', '1', False), ('2026-10-31', '1', True), ('2026-10-31', '0', False)])
def test_daily_builder_keeps_incumbent_and_respects_slate_gate(tmp_path, monkeypatch, day, switch, repaired):
    """Exercise main's daily payload plumbing entirely in a temporary directory."""
    import argparse
    import json
    import pickle
    from datetime import date, datetime, timezone
    import pandas as pd
    from models import nhl_split_toi
    from models.lab import vacated

    class _State:
        def __init__(self, fixed):
            self.ph = self.th = {}
            self.fixed = fixed
            self.incumbent = _State(False) if fixed else None

        def make(self, *args, **kwargs):
            return dict(chain=.6 if self.fixed else .3,
                        split_toi_fallback_used=self.fixed,
                        split_toi_fallback_games=4 if self.fixed else 0), '2026-10-29'

    def get(url, cache):
        if 'espn' in url:
            return dict(events=[dict(competitions=[dict(competitors=[dict(team=dict(abbreviation='NJD')), dict(team=dict(abbreviation='VGK'))])])])
        if '/schedule/' in url:
            return dict(gameWeek=[dict(date=day, games=[dict(id=2026020214, awayTeam=dict(abbrev='NJD'), homeTeam=dict(abbrev='VGK'))])])
        if '/roster/' in url:
            pid = 7 if '/NJD/' in url else 8
            return dict(forwards=[dict(id=pid, firstName=dict(default='Player'), lastName=dict(default=str(pid)), positionCode='C')])
        raise AssertionError('Unexpected public request')

    monkeypatch.setenv('NHL_SPLIT_TOI_FALLBACK', switch)
    monkeypatch.setattr(nhl_split_toi, 'PROMOTED', True)
    monkeypatch.setattr(vacated, 'prepare_daily', lambda *a: {})
    monkeypatch.setattr(vacated, 'adjust_daily', lambda model, means, *a: (means, [{} for _ in means]))
    markets = {key: dict(chosen='v3_glm', p0_notes=True) for key in ('player_points', 'player_shots_on_goal')}
    folder = tmp_path / 'models/v2/nhl'
    (folder / 'artifacts/p0').mkdir(parents=True)
    (folder / 'results.json').write_text(json.dumps(dict(markets=markets)))
    for key in markets:
        with (folder / f'artifacts/p0/{key}.pkl').open('wb') as f:
            pickle.dump(_DailyToyModel(), f)
    fake_core = SimpleNamespace(ROOT=tmp_path, date=date, datetime=datetime, timezone=timezone,
                                pd=pd, pickle=pickle, json=json,
                                latest_game_date=lambda: '2026-10-30',
                                load=lambda: ([dict(gameDate='2026-10-30')], {}, {}))
    with monkeypatch.context() as patch:
        patch.setattr(sys, 'path', list(sys.path))
        patch.setattr(sys, 'argv', ['predict_daily.py', '--date', day])
        patch.setitem(sys.modules, 'core', fake_core)
        patch.setitem(sys.modules, 'p0', SimpleNamespace(Core=None, NFLCore=None))
        patch.setitem(sys.modules, 'fetch', SimpleNamespace(get=get))
        patch.setitem(sys.modules, 'v3_features', SimpleNamespace(build3=lambda until, **kwargs: (pd.DataFrame(), _State(nhl_split_toi.enabled(until)))))
        path = Path(__file__).resolve().parents[1] / 'models/v2/nhl/predict_daily.py'
        spec = importlib.util.spec_from_file_location('wave_e_daily_test', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.main()
    output = json.loads((tmp_path / f'data/predictions/nhl_{day}.json').read_text())
    assert len(output['players']) == 2
    for player in output['players'].values():
        for market in player['markets'].values():
            assert market['mean'] == (.6 if repaired else .3)
            assert market.get('split_toi_repaired', False) is repaired
            if repaired:
                assert market['model_incumbent']['mean'] == .3
                assert market['model_incumbent']['pmf'] == [.7, .3]
                assert market['split_toi_fallback_games'] == 4
            else:
                assert 'model_incumbent' not in market
