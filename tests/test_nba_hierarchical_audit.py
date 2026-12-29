"""Statistical invariants and leakage guards for the independent NBA challenger."""
from copy import deepcopy
import pytest
from models.nba_hierarchical_audit import project, export, over_probability


def config():
    roles = {}
    for pos, points, three in [('G', .6, .24), ('F', .45, .16), ('C', .4, .04)]:
        roles[f'{pos}|None|None'] = dict(n=30, points=points, rebounds=.2,
                                       assists=.15, threes=three*.36,
                                       pra=points+.35, three_attempts=three, three_pct=.36)
    return dict(role_train_before='2024-08-01', roles=roles, prior_game_cap=20.,
                new_player_prior_games=8., shooting_prior_attempts=80.)


def game(gid, day, **kw):
    return dict(dict(gid=str(gid), date=day, pid='p', position='G', minutes=30.,
                     starter=1, points=24., rebounds=5., assists=6., threes=3.,
                     three_attempts=8., fga=18., fta=4., turnovers=2.), **kw)


def test_prior_season_player_anchor_survives_six_games():
    old = [game(i, f'2026-03-{i+1:02}', points=30.) for i in range(20)]
    current = [game(100+i, f'2026-10-{i+20:02}', points=10.) for i in range(6)]
    means, meta = project(old+current, '2026-11-02', config())
    assert meta['history_previous_n'] == 20
    assert meta['current_weight'] == pytest.approx(6/26)
    assert means['points'] > 22
    assert meta['rookie'] is None


def test_attempts_and_accuracy_are_separate():
    low = [game(i, f'2026-10-{20+i:02}', threes=2., three_attempts=4.) for i in range(6)]
    high = [dict(r, three_attempts=12.) for r in low]
    a, am = project(low, '2026-11-02', config())
    b, bm = project(high, '2026-11-02', config())
    assert bm['projected_three_attempts'] > am['projected_three_attempts']
    assert bm['projected_three_pct'] < am['projected_three_pct']
    assert a['threes'] == pytest.approx(am['projected_three_attempts']*am['projected_three_pct'])
    assert b['threes'] == pytest.approx(bm['projected_three_attempts']*bm['projected_three_pct'])


def test_recent_start_minutes_and_current_season_reset():
    h = [game('old', '2026-04-01', minutes=40.)]
    h += [game(i, f'2026-10-{20+i:02}', minutes=8., starter=0) for i in range(2)]
    h += [game(i+2, f'2026-10-{22+i:02}', minutes=34.) for i in range(3)]
    _, meta = project(h, '2026-11-02', config())
    assert meta['projected_minutes'] == pytest.approx(34.)
    assert meta['minute_source'] == 'recent_starts'
    h[-1]['starter'] = 0
    _, meta = project(h, '2026-11-02', config())
    assert meta['minute_source'] == 'recent_appearances'


def test_no_history_position_prior_and_missing_attempts():
    g, gm = project([], '2026-11-02', config(), position='G')
    c, cm = project([], '2026-11-02', config(), position='C')
    assert g['threes'] > c['threes']
    assert 'role_archetype:G' in gm['prior_source']
    assert cm['rookie'] is None
    h = [game(i, f'2026-10-{20+i:02}', three_attempts=None) for i in range(6)]
    means, meta = project(h, '2026-11-02', config())
    assert meta['three_attempts_history_n'] == 0
    assert means['threes'] > 0


@pytest.mark.parametrize('day', ['2026-11-02', '2026-11-03'])
def test_same_day_and_future_results_are_rejected(day):
    with pytest.raises(ValueError, match='strictly before'):
        project([game(1, day)], '2026-11-02', config())


def test_duplicate_games_and_future_profiles_rejected():
    h = [game(1, '2026-10-20')]
    with pytest.raises(ValueError, match='Duplicate'):
        project(h+h, '2026-11-02', config())
    with pytest.raises(ValueError, match='Profile'):
        project([], '2026-11-02', config(), position='G',
                profile=dict(asof='2026-11-02', source='draft', nba_rates={}))
    cfg = deepcopy(config())
    cfg['role_train_before'] = '2026-11-03'
    with pytest.raises(ValueError, match='training'):
        project(h, '2026-11-02', cfg)


def test_joint_pra_and_normalized_distribution():
    means, _ = project([game(1, '2026-10-20')], '2026-11-02', config())
    assert means['pra'] == pytest.approx(sum(means[s] for s in ['points', 'rebounds', 'assists']))
    p = export(means['threes'], .2)['pmf']
    assert sum(p) == pytest.approx(1.)
    assert min(p) >= 0
    assert sum(p[:3]) == pytest.approx(1-over_probability(means['threes'], 2.5, .2), abs=1e-7)
