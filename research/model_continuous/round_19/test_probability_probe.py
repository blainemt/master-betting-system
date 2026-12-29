import math
from research.model_continuous.round_19.probability_probe import candidate_probability, eligible

P = {'leg_prob': {'nba|prop': {'w': .13, 'model_cap': .95}, 'nhl|prop': {'w': .35, 'model_cap': .95}}}

def test_legacy_and_blend_are_switchable():
    assert candidate_probability(.90, .8, 'nhl', 'PROP:player_points', P)['probability'] == .90
    x = candidate_probability(.90, .8, 'nhl', 'PROP:player_points', P, enabled=True)
    assert math.isclose(x['probability'], .835)
    assert x['raw_model_p'] == .90 and x['method'] == 'leg_prob'

def test_95_boundary_falls_back_and_cannot_qualify():
    below = candidate_probability(.949999, .8, 'nba', 'PROP:player_points', P, enabled=True)
    for p in (.95, .99, 1.):
        x = candidate_probability(p, .8, 'nba', 'PROP:player_points', P, enabled=True)
        assert x['probability'] == .8 and x['method'] == 'ask_fallback'
        assert not eligible({'inclusion': 'include', 'ask': .8}, x['probability'])
    assert below['probability'] > .8

def test_same_side_probabilities_are_not_made_from_opposite_side_ask():
    yes = candidate_probability(.4, .45, 'nhl', 'PROP:player_points', P, enabled=True)
    no = candidate_probability(.6, .65, 'nhl', 'PROP:player_points', P, enabled=True)
    assert math.isclose(yes['probability'], .4325)
    assert math.isclose(no['probability'], .6325)
    assert not math.isclose(1 - yes['probability'], no['probability'])

def test_invalid_or_unregistered_inputs_fail_closed():
    for p, a in [(None,.8),(.8,None),(float('nan'),.8),(.8,0),(.8,1),(-.1,.8)]:
        assert candidate_probability(p,a,'nhl','PROP:player_points',P,enabled=True) is None
    assert candidate_probability(.8,.7,'nfl','PROP:player_points',P,enabled=True) is None
    assert candidate_probability(.8,.7,'nhl','TOTAL',P,enabled=True) is None
