from research.cal89.wave14_backtest import build, robustness, selected_summary


def row(**kw):
    return dict(dict(source='test', timing='pregame', league='nhl', market='points',
                     player='A', selection='under', p=.89, ask=.74, starter=True,
                     in_lineup=True, date='2026-10-21', event_id='g', y=1), **kw)


def test_selection_before_grading_and_rules_fail_closed():
    rows = [row(), row(y=None), row(p=.889), row(ask=.901), row(ask=.739),
            row(starter=1), row(in_lineup='true'), row(player=None)]
    before = [r.copy() for r in rows]
    groups = build(rows)
    props = groups['nhl/test/pregame/nhl_points_under']
    assert props['numeric_joint']['overall']['selected'] == 4
    assert props['confirmed_joint']['overall']['selected'] == 2
    assert props['confirmed_joint']['overall']['n'] == 1
    assert props['confirmed_joint']['overall']['ungraded'] == 1
    assert rows == before


def test_cluster_balance_and_missing_identity():
    rows = [row() for _ in range(9)] + [row(event_id='h', y=0), row(event_id=None, y=0)]
    s = selected_summary(rows)
    assert s['hit_rate'] == 9/11
    assert s['game_balanced_hit_rate'] == .5
    assert s['known_game_clusters'] == 2 and s['missing_game_rows'] == 1
    assert s['largest_game_share'] == 9/11


def test_night_holdouts_unknown_dates_and_single_night():
    s = robustness([row(), row(date='2026-10-22', y=0), row(date='unknown')])
    assert s['overall']['n'] == 3 and s['unknown_date_selected'] == 1
    assert s['leave_one_night_out']['2026-10-21']['n'] == 1
    assert s['leave_one_night_out_hit_range'] == [0, 1]
    assert robustness([row()])['leave_one_night_out_hit_range'] is None
    assert robustness([])['overall']['hit_rate'] is None


def test_sources_timing_market_and_leagues_remain_separate():
    groups = build([row(), row(source='other'), row(timing='live'),
                    row(league='nba'), row(market='assists'), row(league='mlb')])
    assert len(groups) == 5
    assert all(c['captures'] == 1 for c in groups.values())


def test_model_only_diagnostic_does_not_unlock_joint_selection():
    c = next(iter(build([row(ask=.95), row(p=.889), row(p=float('nan'))]).values()))
    assert c['model_ge89']['overall']['n'] == 1
    assert c['numeric_joint']['overall']['selected'] == 0
    assert c['confirmed_joint']['overall']['selected'] == 0
