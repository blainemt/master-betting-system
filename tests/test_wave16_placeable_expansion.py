import pytest
from scripts.game_lines.wave16_placeable_expansion import observation


def candidate(**updates):
    return dict(dict(league='nba', market='TOTAL', player=None,
                     event_id='e', selection='over', line=220.5,
                     venue='Kalshi', venue_price=.88, mid=.99), **updates)


@pytest.mark.parametrize('p,ask,mid,expected', [
    (.89, .88, .10, True),
    (.88, .88, .99, False),
    (None, .88, .99, False),
    (.95, .79, .99, False),
    (.95, .80, .10, True),
    (.99, .91, .99, False),
    (.89, 0, .99, False),
])
def test_admission_uses_model_and_ask_only(p, ask, mid, expected):
    result = observation(candidate(venue_price=ask, mid=mid), {'prob': p})
    assert result['admitted'] is expected
    assert result['model_p'] == p
    assert result['ask'] == ask
    assert result['mid'] == mid


def test_unavailable_mid_stays_null_and_no_prop_confirmation_needed():
    row = candidate()
    del row['mid']
    result = observation(row, {'prob': .90, 'version': 'fixture'})
    assert result['mid'] is None
    assert result['admitted']
    assert result['model_source'].startswith('top_lists.model_prob')


def test_excluded_model_cannot_be_rescued_by_stale_row_probability():
    result = observation(candidate(p_model=.99, hit_prob=.99),
                         {'prob': .99, 'skip': 'retired model'})
    assert result['model_p'] is None
    assert not result['admitted']
    assert result['model_exclusion'] == 'retired model'
