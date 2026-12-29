from research.cal89.wave13_joint import build, cell, confirmed


def row(**kwargs):
    return dict(dict(league='nba', source='test', timing='pregame', p=.89, ask=.74,
                     player='A', starter=True, in_lineup=True, y=1,
                     event_id='g', date='2026-10-21'), **kwargs)


def test_joint_boundaries_and_role_fail_closed():
    rows = [row(), row(ask=.739), row(p=.889), row(ask=.901),
            row(starter=None), row(in_lineup=None), row(starter=1),
            row(player=None), row(y=None), row(starter=False)]
    result = cell(rows)
    assert result['joint_confirmed']['n'] == 1
    assert result['numeric_joint']['n'] == 6
    assert result['numeric_role_exclusions'] == {
        'missing_or_nonboolean_confirmation': 3,
        'team_market_not_applicable': 1, 'explicit_false': 1}
    assert not confirmed(row(in_lineup='true'))


def test_empty_is_no_evidence_and_sources_leagues_timing_separate():
    cohorts = build([row(), row(league='nhl', y=0), row(source='other'),
                     row(timing='live'), row(league='mlb')])
    assert len(cohorts) == 4
    assert cohorts['nhl/test/pregame']['joint_confirmed']['wins'] == 0
    empty = cell([row(in_lineup=None)])['joint_confirmed']
    assert empty['hit_rate'] is None and empty['wilson95'] == (None, None)
    assert not empty['supports_ge89_descriptively']


def test_high_point_estimate_alone_does_not_support_claim():
    assert not cell([row() for _ in range(10)])['joint_confirmed']['supports_ge89_descriptively']
    assert cell([row() for _ in range(40)])['joint_confirmed']['supports_ge89_descriptively']


def test_invalid_numeric_inputs_and_no_input_mutation():
    for value in (None, True, float('nan'), float('inf')):
        assert cell([row(p=value)])['joint_confirmed']['n'] == 0
    r = row()
    before = r.copy()
    cell([r])
    assert r == before
