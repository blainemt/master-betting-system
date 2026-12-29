import pytest

from research.cal89.wave16_backtest import build


def leg(p=.92, **kw):
    return dict(dict(source='test', league='nba', timing='pregame', date='2026-10-21',
                     market='Spread', event_id='g', p=p, ask=.90, y=1), **kw)


def cohort(rows):
    return build(rows)['test/nba/pregame']


def test_bucket_boundaries_and_partition():
    c = cohort([leg(p) for p in (.889, .89, .9199, .92, .9499, .95, 1.0)])
    b = c['model_buckets']
    assert [b[k]['full_admit']['n'] for k in ('ge89','89to92','92to95','95plus')] == [6,2,2,2]


def test_mid_never_becomes_model_or_gap():
    c = cohort([leg(.88, mid=.99), leg(.95, mid=.89, ask=.79),
                leg(.90, mid=.70), leg(None, mid=.99)])
    assert c['model_buckets']['ge89']['ask90_gap15']['n'] == 1
    m = c['market_mid_comparison_only']
    assert m['mid_ge89_captures'] == 3
    assert m['below_model89']['n'] == 1
    assert m['overlap_model_ge89']['n'] == 0


def test_canonical_model_precedence_and_missing_mid():
    c = cohort([leg(.99, p_model=.88, mid=.99), leg(.90, live_p=.99, blended_p=.99)])
    assert c['model_buckets']['ge89']['full_admit']['mean_model_p'] == .90
    assert c['market_mid_comparison_only']['mid_missing_or_invalid'] == 1


def test_numeric_vs_confirmation_and_ungraded():
    c = cohort([leg(.92, player='P', starter=True, in_lineup=None), leg(.92, y=None)])
    b = c['model_buckets']['92to95']
    assert b['ask90_gap15']['selected'] == 2
    assert b['ask90_gap15']['n'] == 1
    assert b['full_admit']['selected'] == 1
    assert b['full_admit']['n'] == 0
    assert b['full_admit']['hit_rate'] is None


@pytest.mark.parametrize('ask,expected', [(0,0),(.90,1),(.90001,0),(.80,1),(.7999,0)])
def test_unchanged_ask_gap_boundaries(ask, expected):
    assert cohort([leg(.95, ask=ask)])['model_buckets']['ge89']['ask90_gap15']['n'] == expected
