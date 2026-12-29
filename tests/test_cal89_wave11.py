from research.cal89.wave11_backtest import SCENARIOS, night_inventory, stress
from research.cal89.wave10_backtest import numeric


def row(**kw):
    return dict(dict(source='test', timing='pregame', league='nba', player='A',
                     market='PROP:player_points', selection='over', p=.89, ask=.90,
                     y=1, date='2026-10-21', event_id='game'), **kw)


def test_all_18_counterfactual_cells_and_no_mutation():
    from engine import parlay_rules as rules
    before = rules.MAX_MODEL_ASK_GAP
    r = row(p=.86)
    report = stress([r])['test/pregame/nba_props_yes']
    assert len(SCENARIOS) == len(report) == 18
    assert report['model85_ask90_gap15']['n'] == 1
    assert report['model87_ask90_gap15']['n'] == 0
    assert report['model89_ask90_gap15']['hit_rate'] is None
    assert r['p'] == .86 and rules.MAX_MODEL_ASK_GAP == before


def test_caps_gap_and_invalid_inputs():
    assert numeric(row(p=.89, ask=.74), .89, .90, .15)
    assert not numeric(row(p=.89, ask=.739), .89, .90, .15)
    assert numeric(row(p=.89, ask=.739), .89, .90, .20)
    for bad in (True, None, float('nan'), float('inf')):
        assert not numeric(row(p=bad))
    r = stress([row(ask=.93)])['test/pregame/nba_props_yes']
    assert r['model89_ask92_gap15']['n'] == 0
    assert r['model89_ask93_gap15']['n'] == 1


def test_graded_source_timing_separation_and_role_ci():
    rs = [row(), row(y=0, starter=True, in_lineup=True), row(y=None),
          row(source='other'), row(timing='live')]
    r = stress(rs)['test/pregame/nba_props_yes']['model89_ask90_gap15']
    assert r['n'] == 2 and r['wins'] == 1
    assert r['captured_role']['n'] == 1 and r['captured_role']['wins'] == 0
    assert 0 < r['wilson95'][0] < .5 < r['wilson95'][1] < 1
    assert night_inventory(rs)['test/pregame/2026-10-21']['binary'] == 2


def test_supply_uses_archived_model_without_inventing_outcomes():
    r = stress([row(p=.99, p_model=.875, y=None)], supply=True)
    cells = r['test/pregame/nba_props_yes']
    assert cells['model87_ask90_gap15'] == dict(n=1, captured_role_n=0)
    assert cells['model89_ask90_gap15']['n'] == 0


def test_night_all_counts_survive_filter_iteration():
    from research.cal89.wave11_backtest import night_filters
    nights = night_filters([row(), row(y=0), row(y=None), row(date='2026-10-22')])
    first = nights['test/pregame/2026-10-21']
    assert first['all']['n'] == 2 and first['all']['wins'] == 1
    assert first['joint_89_90_gap15']['n'] == 2
    assert nights['test/pregame/2026-10-22']['all']['n'] == 1
