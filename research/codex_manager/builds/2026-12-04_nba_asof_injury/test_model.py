"""Synthetic tests only. No actual games, injuries, prices, or results are read."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location('nba_injury_model', Path(__file__).with_name('model.py'))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def fixtures():
    games = pd.DataFrame([dict(game_id='g', home_team='H', away_team='A',
                               decision_at='2026-01-01T18:00:00Z',
                               start_at='2026-01-01T19:00:00Z')])
    reports = pd.DataFrame([
        dict(report_id='old', game_id='g', team='H', published_at='2026-01-01T16:00:00Z', received_at='2026-01-01T16:01:00Z', complete=True),
        dict(report_id='late', game_id='g', team='H', published_at='2026-01-01T17:00:00Z', received_at='2026-01-01T18:01:00Z', complete=True),
    ])
    entries = pd.DataFrame([dict(report_id='old', player_id='p', status='out'),
                            dict(report_id='late', player_id='p', status='available')])
    return games, reports, entries


def test_receipt_cutoff_and_missing_is_unknown():
    games, reports, entries = fixtures()
    x = mod.injury_features(games, reports, entries).iloc[0]
    assert x.home_out == 1 and x.home_available == 0
    assert x.home_injury_covered == 1 and x.away_injury_covered == 0
    assert pd.isna(x.away_out)
    reports.loc[reports.report_id == 'late', 'received_at'] = '2026-01-01T17:30:00Z'
    x = mod.injury_features(games, reports, entries).iloc[0]
    assert x.home_out == 0 and x.home_available == 1


def test_incomplete_newest_does_not_hide_behind_older_report():
    games, reports, entries = fixtures()
    reports.loc[reports.report_id == 'late', ['received_at', 'complete']] = ['2026-01-01T17:30:00Z', False]
    x = mod.injury_features(games, reports, entries).iloc[0]
    assert x.home_injury_covered == 0 and pd.isna(x.home_out)


def test_reject_ambiguous_identities_and_naive_timestamps():
    games, reports, entries = fixtures()
    with pytest.raises(ValueError):
        mod.injury_features(games, reports, pd.concat([entries, entries.iloc[[0]]]))
    games.loc[0, 'decision_at'] = '2026-01-01 18:00:00'
    with pytest.raises(ValueError):
        mod.injury_features(games, reports, entries)


def test_walk_forward_never_uses_same_date_or_unfinished_results():
    rows = []
    for i, (date, win) in enumerate([('2026-01-01', 0), ('2026-01-02', 1),
                                     ('2026-01-03', 0), ('2026-01-03', 1),
                                     ('2026-01-04', 0)]):
        row = dict(game_id=str(i), game_date=date, decision_at=date+'T18:00:00Z',
                   start_at=date+'T19:00:00Z', final_at=date+'T22:00:00Z', home_win=win)
        row.update({x: float(i) for x in mod.BASE_FEATURES})
        row.update({f'{s}_{name}': 0 for s in ('home','away')
                    for name in ('injury_covered', *mod.STATUSES)})
        rows.append(row)
    df = pd.DataFrame(rows)
    first = mod.walk_forward(df, min_train=2).set_index('game_id')
    changed = df.copy(); changed.loc[2:3, 'home_win'] = 1 - changed.loc[2:3, 'home_win']
    second = mod.walk_forward(changed, min_train=2).set_index('game_id')
    assert first.loc['2', 'home_win_probability'] == second.loc['2', 'home_win_probability']
    assert first.loc['3', 'home_win_probability'] == second.loc['3', 'home_win_probability']
    assert first.loc['4', 'home_win_probability'] != second.loc['4', 'home_win_probability']
    df.loc[1, 'final_at'] = '2026-01-03T19:00:00Z'
    assert '2' not in mod.walk_forward(df, min_train=2).game_id.values
