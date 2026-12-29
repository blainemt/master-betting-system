import json, os, pytest
from models import nfl_served_p as S
from scripts import nfl_pool, daily_plan

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_env_parsing_matches_original_daily_plan_semantics(monkeypatch):
    monkeypatch.delenv('NFL_FLOOR_HAIRCUT', raising=False)
    assert S.nfl_floor_haircut() == 0.02
    for raw, want in [('', .02), ('0', 0.0), ('0.03', .03), ('-1', .02), ('nope', .02), ('nan', .02), ('inf', .02)]:
        monkeypatch.setenv('NFL_FLOOR_HAIRCUT', raw)
        got = S.nfl_floor_haircut()
        assert got == want
    assert S.nfl_haircut_flag(0.02) == 'nfl haircut -2pp' and S.nfl_haircut_flag(0.025) == 'nfl haircut -2.5pp'


def test_daily_plan_shares_the_same_functions():
    assert daily_plan.nfl_floor_haircut is S.nfl_floor_haircut
    assert daily_plan.nfl_haircut_flag is S.nfl_haircut_flag
    assert daily_plan.NFL_FLOOR_HAIRCUT_DEFAULT == S.NFL_FLOOR_HAIRCUT_DEFAULT == 0.02


def test_apply_and_serve_leg(monkeypatch):
    monkeypatch.delenv('NFL_FLOOR_HAIRCUT', raising=False)
    assert S.apply_nfl_haircut(None) == (None, 0.02)
    assert S.apply_nfl_haircut(0.01)[0] == 0.0           # floors at 0 like the original
    y = S.serve_nfl_leg(0.85, 'yes', ask=0.80, source='quantiles')
    assert y['model_p'] == pytest.approx(0.83) and y['model_pre_nfl_haircut'] == 0.85
    assert y['p_source'] == 'nfl_served_p_v1:quantiles' and y['flags'] == ['nfl haircut -2pp']
    assert y['p_ev_ask_capped'] == pytest.approx(0.80)
    n = S.serve_nfl_leg(0.85, 'no', ask=0.2)
    assert n['model_p'] == pytest.approx(0.13) and n['model_pre_nfl_haircut'] == pytest.approx(0.15)
    off = S.serve_nfl_leg(0.85, 'yes', h=0)
    assert off['model_p'] == 0.85 and off['flags'] == []
    monkeypatch.setenv('NFL_FLOOR_HAIRCUT', '0')
    assert S.serve_nfl_leg(0.85)['model_p'] == 0.85      # env read at call time
    assert S.serve_nfl_leg(None) is None
    with pytest.raises(ValueError):
        S.serve_nfl_leg(1.2)
    with pytest.raises(ValueError):
        S.serve_nfl_leg(.5, 'maybe')


def test_p_helpers():
    q = [10, 20, 30, 40]
    assert S.p_yes_from_quantiles(q, 25) == .5 and S.p_yes_from_quantiles(q, 30) == .25 and S.p_yes_from_quantiles([], 1) is None
    pmf = [.1, .2, .3, .4]                               # line 1.5 -> k=2 -> P(X>=2)=.7
    assert S.p_yes_from_pmf(pmf, 1.5) == pytest.approx(.7) and S.p_yes_from_pmf(pmf, -1.5) is None


def test_guard_flags_unrouted_nfl_legs():
    assert S.nfl_leg_problems({'ticker': 'KXNBAPTS-1'}) == []
    assert len(S.nfl_leg_problems({'ticker': 'KXNFLRECYDS-X', 'model_p': .9})) == 2
    ok = dict(S.serve_nfl_leg(.9), ticker='KXNFLRECYDS-X')
    assert S.nfl_leg_problems(ok) == []


def _fx():
    mk = lambda tk, ser, line, ya, na, sub: dict(status='active', ticker=tk, event_ticker=f'{ser}-26DEC06AAABBB', floor_strike=line,
        yes_ask_dollars=str(ya), no_ask_dollars=str(na), yes_bid_dollars=str(ya - .01), no_bid_dollars=str(na - .01), yes_sub_title=sub)
    markets = [mk('KXNFLRECYDS-26DEC06AAABBB-X-20', 'KXNFLRECYDS', 19.5, .60, .41, 'Al Player: 20+'),
               mk('KXNFLREC-26DEC06AAABBB-X-3', 'KXNFLREC', 2.5, .70, .31, 'Al Player: 3+'),
               mk('KXNFLSPREAD-26DEC06AAABBB-X', 'KXNFLSPREAD', 3.5, .5, .5, 'AAA wins by over 3.5'),
               dict(markets_inactive=1, status='closed', event_ticker='KXNFLREC-26DEC06AAABBB', ticker='z')]
    pred = {'players': {'a': {'display': 'Al Player', 'team': 'AAA', 'event_id': '2026_14_AAA_BBB', 'markets': {
        'player_reception_yds': {'quantiles': list(range(1, 100))}, 'player_receptions': {'pmf': [.05, .1, .15, .3, .4]}}}}}
    return markets, pred


def test_pool_routes_yards_and_receptions_through_one_haircut(monkeypatch):
    monkeypatch.delenv('NFL_FLOOR_HAIRCUT', raising=False)
    markets, pred = _fx()
    rows = nfl_pool.build_pool(markets, pred)
    assert {r['ser'] for r in rows} == {'KXNFLRECYDS', 'KXNFLREC'}   # spreads/unknowns are not priced here
    y = next(r for r in rows if r['ser'] == 'KXNFLRECYDS')
    assert y['model_pre_nfl_haircut'] == pytest.approx(80 / 99) and y['model_p_exact'] == pytest.approx(80 / 99 - .02, abs=1e-5)
    r = next(r for r in rows if r['ser'] == 'KXNFLREC')
    assert r['model_pre_nfl_haircut'] == pytest.approx(.7) and r['model_p_exact'] == pytest.approx(.68)
    assert all(S.nfl_leg_problems(dict(x, ticker=x['t'])) == [] for x in rows)
    monkeypatch.setenv('NFL_FLOOR_HAIRCUT', '0')
    off = nfl_pool.build_pool(markets, pred, sides=('yes', 'no'))
    assert len(off) == 4 and all(x['model_p_exact'] == x['model_pre_nfl_haircut'] for x in off)
    no = next(x for x in off if x['ser'] == 'KXNFLREC' and x['side'] == 'no')
    assert no['model_p_exact'] == pytest.approx(.3) and no['ask'] == .31


LEG = os.path.join(ROOT, 'data', 'predictions', 'nfl_2026-11-29_v4.json')
MK = os.path.join(ROOT, 'research', 'live_snipe', 'nov29_live500x', 'mkts.json')
OLD = os.path.join(ROOT, 'research', 'live_snipe', 'nov29_live500x', 'pool.json')


@pytest.mark.skipif(not all(os.path.exists(f) for f in (LEG, MK, OLD)), reason='Nov 29 slate inputs absent')
def test_haircut_zero_reproduces_legacy_nov29_pool_exactly(monkeypatch):
    monkeypatch.setenv('NFL_FLOOR_HAIRCUT', '0')
    games = json.load(open(os.path.join(ROOT, 'data', 'predictions', 'games_2026-11-29.json')))['games']
    new = {r['t']: r for r in nfl_pool.build_pool(json.load(open(MK)), json.load(open(LEG)), games)}
    old = {r['t']: r for r in json.load(open(OLD))}
    assert set(old) <= set(new)
    assert all(new[t]['model_p'] == old[t]['model_p'] and new[t]['ask'] == old[t]['ask'] for t in old)


def test_explicit_haircut_is_validated():
    for bad in (-0.01, float('inf'), float('nan')):
        with pytest.raises(ValueError):
            S.apply_nfl_haircut(.9, bad)
        with pytest.raises(ValueError):
            S.serve_nfl_leg(.9, 'yes', h=bad)


def test_wsh_was_mapping_in_both_positions_and_unknown_team():
    assert nfl_pool.event_code('2026_12_WAS_ARI') == 'WASARI' == nfl_pool.event_code('2026_12_WSH_ARI')
    assert nfl_pool.event_code('2026_12_ARI_WSH') == 'ARIWAS'
    g = lambda home, away, p: dict(league='NFL', home_abbr=home, away_abbr=away, p_home_win=p)
    mk = lambda ev, team, ya, na: dict(status='active', ticker=f'KXNFLGAME-26DEC06{ev}-{team}', event_ticker=f'KXNFLGAME-26DEC06{ev}',
        yes_ask_dollars=str(ya), no_ask_dollars=str(na), yes_bid_dollars=str(ya - .01), no_bid_dollars=str(na - .01))
    pred = {'players': {}}
    games = [g('ARI', 'WSH', .7), g('WSH', 'DAL', .4)]
    rows = nfl_pool.build_pool([mk('WASARI', 'ARI', .7, .31), mk('WASARI', 'WAS', .3, .71), mk('DALWAS', 'WAS', .4, .61),
                                mk('XXXYYY', 'XXX', .5, .5)], pred, games, h=0.0)
    by = {r['t'].split('-')[-2][7:] + '-' + r['t'].split('-')[-1]: r['model_p_exact'] for r in rows}
    assert by == {'WASARI-ARI': pytest.approx(.7), 'WASARI-WAS': pytest.approx(.3), 'DALWAS-WAS': pytest.approx(.4)}


def test_pool_keeps_forecast_flags_and_injury_status():
    markets, pred = _fx()
    mkt = pred['players']['a']['markets']['player_reception_yds']
    mkt['flags'] = ['thin history']; mkt['inputs'] = {'current_injuries': {'own': {'status': 'Questionable'}}}
    r = next(x for x in nfl_pool.build_pool(markets, pred, h=0.02) if x['ser'] == 'KXNFLRECYDS')
    assert r['inj'] == 'Questionable' and r['flags'] == ['thin history', 'nfl haircut -2pp']
