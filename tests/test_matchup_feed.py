"""As-of correctness + byte-identical-when-off tests for engine/matchup_feed.py and the ctx wiring in engine/matchup_terms.py."""
import json, math, os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from engine import matchup_feed as mf, matchup_terms as mt, cal_blend

KEYS = ['minutes', 'points', 'rebounds', 'assists', 'threePointFieldGoalsMade-threePointFieldGoalsAttempted', 'steals', 'blocks']

def _write(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(obj, open(p, 'w'))

def make_raw(tmp, schedule, box):
    """schedule: {date: [(eid, home, away)]}; box: {eid: {team: [(name, minutes, pts, reb, ast, tpm, stl, blk)]}}."""
    raw = str(tmp)
    for d, evs in schedule.items():
        _write(f'{raw}/nba_v2/scoreboard/{d}.json', {'events': [dict(id=e, date=d + 'T00:00Z', competitions=[dict(competitors=[
            dict(homeAway='home', team=dict(abbreviation=h)), dict(homeAway='away', team=dict(abbreviation=a))])]) for e, h, a in evs]})
    for eid, teams in box.items():
        pl = []
        for team, ps in teams.items():
            ath = [dict(athlete=dict(id=n, displayName=n), starter=True, stats=[str(m), str(pt), str(rb), str(a), f'{tp}-{tp + 2}', str(s), str(b)])
                   for n, m, pt, rb, a, tp, s, b in ps]
            pl.append(dict(team=dict(abbreviation=team), statistics=[dict(keys=KEYS, athletes=ath)]))
        _write(f'{raw}/nba_v2/box/{eid}.json', {'players': pl})
    return raw

PTS = [10, 20, 30, 12, 25, 18]
DATES = ['2026-11-01', '2026-11-02', '2026-11-05', '2026-11-06', '2026-11-08', '2026-11-09']  # AAA home each time; gaps: -,1,3,1,2,1 days

@pytest.fixture
def world(tmp_path):
    sched, box = {}, {}
    for i, (d, p) in enumerate(zip(DATES, PTS)):
        eid = str(1000 + i); opp = 'BBB' if i != 1 else 'CCC'
        sched.setdefault(d, []).append((eid, 'AAA', opp))
        box[eid] = {'AAA': [('Star One', 30, p, 5, 3, 2, 1, 0)], opp: [('Other', 20, 5, 5, 5, 1, 0, 0)]}
    # BBB also plays CCC on 2026-11-08 (so BBB is on a back-to-back when it visits AAA 11-09) and AAA/BBB 11-10 future game
    sched['2026-11-08'].append(('2000', 'CCC', 'BBB')); box['2000'] = {'CCC': [('C Guy', 20, 1, 1, 1, 0, 0, 0)], 'BBB': [('B Guy', 20, 1, 1, 1, 0, 0, 0)]}
    sched['2026-11-10'] = [('3000', 'AAA', 'BBB')]
    return make_raw(tmp_path, sched, box), sched, box

def test_ewm_matches_pandas():
    pd = pytest.importorskip('pandas')
    v = [3.0, 8.0, 1.0, 9.0, 4.0, 4.0, 12.0]
    assert math.isclose(mf.ewm_last(v), pd.Series(v).ewm(halflife=3, adjust=False).mean().iloc[-1], rel_tol=1e-12)

def test_f_ewm3_uses_only_prior_dates(world):
    raw, _, _ = world; lg = mf.Logs(raw)
    f = mf.features('Star One', '1005', 'PROP:player_points', logs=lg)   # game on 11-09: prior = first 5 games
    assert math.isclose(f['f_ewm3'], mf.ewm_last(PTS[:5]), rel_tol=1e-12) and f['n_form'] == 5 and f['asof_date'] == '2026-11-09'
    f0 = mf.features('Star One', '3000', 'PROP:player_points', logs=lg)  # future game 11-10: prior = all 6 (box exists for all)
    assert math.isclose(f0['f_ewm3'], mf.ewm_last(PTS), rel_tol=1e-12)

def test_no_leakage_from_same_day_or_later_games(world, tmp_path_factory):
    raw, sched, box = world
    base = mf.features('Star One', '1005', 'PROP:player_points', logs=mf.Logs(raw))['f_ewm3']
    # change the target game's own (same-day) box line and add an extreme later game: feature must not move
    box2 = json.loads(json.dumps(box)); box2['1005']['AAA'][0] = ('Star One', 30, 999, 5, 3, 2, 1, 0)
    sched2 = {d: list(v) for d, v in sched.items()}; box2['3000'] = {'AAA': [('Star One', 30, 777, 5, 3, 2, 1, 0)], 'BBB': [('B Guy', 20, 1, 1, 1, 0, 0, 0)]}
    raw2 = make_raw(tmp_path_factory.mktemp('leak'), sched2, box2)
    assert mf.features('Star One', '1005', 'PROP:player_points', logs=mf.Logs(raw2))['f_ewm3'] == base

def test_min_games_and_unknown_market_and_player(world):
    lg = mf.Logs(world[0])
    assert mf.features('Star One', '1001', 'PROP:player_points', logs=lg)['f_ewm3'] is None       # only 1 prior game
    assert mf.features('Star One', '1002', 'PROP:player_points', logs=lg)['f_ewm3'] is None       # 2 prior games (<3)
    assert mf.features('Star One', '1003', 'PROP:player_points', logs=lg)['f_ewm3'] is not None   # 3 prior games
    assert mf.features('Star One', '1005', 'PROP:player_fantasy', logs=lg)['f_ewm3'] is None
    f = mf.features('Nobody', '1005', 'PROP:player_points', logs=lg); assert f['f_ewm3'] is None and f['b2b'] is None

def test_combo_stat_needs_every_component_and_sums(world):
    lg = mf.Logs(world[0])
    f = mf.features('Star One', '1005', 'PROP:player_points_rebounds_assists', logs=lg)
    assert math.isclose(f['f_ewm3'], mf.ewm_last([p + 5 + 3 for p in PTS[:5]]), rel_tol=1e-12)

def test_b2b_flags_from_schedule(world):
    lg = mf.Logs(world[0]); g = lambda e: mf.features('Star One', e, 'PROP:player_points', logs=lg)
    assert (g('1001')['b2b'], g('1001')['opp_b2b']) == (1, 0)   # AAA 11-01 -> 11-02 is a back-to-back; CCC's first game
    assert g('1002')['b2b'] == 0                                 # 3 days rest
    assert (g('1003')['b2b'], g('1004')['b2b']) == (1, 0)        # 11-05 -> 11-06 b2b; 11-06 -> 11-08 not
    f = g('1005'); assert (f['b2b'], f['opp_b2b'], f['team'], f['opp']) == (1, 1, 'AAA', 'BBB')  # BBB played CCC 11-08, visits 11-09
    assert g('1000')['b2b'] is None and g('1000')['status'].startswith('no prior box scores')   # opener: player has no prior game, nothing to compute

def test_unplayed_future_game_flags_come_from_schedule(world):
    lg = mf.Logs(world[0]); f = mf.features('Star One', '3000', 'PROP:player_points', logs=lg)
    assert (f['b2b'], f['opp_b2b']) == (1, 1)    # AAA and BBB both played 11-09 -> both on a back-to-back on 11-10

def test_player_team_not_in_event(world):
    lg = mf.Logs(world[0]); f = mf.features('Star One', '2000', 'PROP:player_points', logs=lg)   # CCC vs BBB: Star One is AAA
    assert f['b2b'] is None and 'not in event' in f['status']

def test_dnp_excluded(tmp_path):
    sched = {d: [(str(i), 'AAA', 'BBB')] for i, d in enumerate(['2026-11-01', '2026-11-03', '2026-11-05', '2026-11-07', '2026-11-09'])}
    box = {str(i): {'AAA': [('Star One', 30, 10, 5, 3, 2, 1, 0)], 'BBB': [('X', 20, 1, 1, 1, 0, 0, 0)]} for i in range(5)}
    box['2']['AAA'][0] = ('Star One', 0, 50, 5, 3, 2, 1, 0)   # 0 minutes -> not in logs (build_logs rule)
    lg = mf.Logs(make_raw(tmp_path, sched, box))
    f = mf.features('Star One', '4', 'PROP:player_points', logs=lg); assert f['n_form'] == 3 and math.isclose(f['f_ewm3'], 10.0)

# ---- wiring ----
def test_ctx_from_row_does_not_touch_feed_when_all_terms_off(monkeypatch):
    assert not mt.any_live()   # shipped params: every term live:false
    def boom(*a, **k): raise AssertionError('feed must not run with all terms off')
    monkeypatch.setattr(mf, 'features_for_row', boom)
    row = dict(league='nba', player='Star One', event_id='1', market='PROP:player_points', projected_stat=20.0)
    assert mt.ctx_from_row(row) == dict(market='PROP:player_points', projected_stat=20.0)

def test_ctx_from_row_fills_features_when_a_term_is_live(monkeypatch):
    monkeypatch.setattr(mt, 'any_live', lambda *a, **k: True)
    monkeypatch.setattr(mf, 'features_for_row', lambda row, logs=None: dict(f_ewm3=22.0, b2b=1, opp_b2b=0))
    c = mt.ctx_from_row(dict(league='nba', market='PROP:player_points', projected_stat=20.0, b2b=0))
    assert c == dict(market='PROP:player_points', projected_stat=20.0, b2b=0, f_ewm3=22.0, opp_b2b=0)   # row's own b2b wins
    monkeypatch.setattr(mf, 'features_for_row', lambda row, logs=None: (_ for _ in ()).throw(RuntimeError('x')))
    assert mt.ctx_from_row(dict(market='PROP:player_points')) == dict(market='PROP:player_points')   # feed failure never raises

def test_flags_off_cal_prob_identical_with_or_without_features(monkeypatch):
    rows = [(p / 100, m, s, lg) for p in range(5, 96, 3) for m in (None, .4, .62) for s in ('over', 'under') for lg in ('nba', 'nhl')]
    feat = dict(market='PROP:player_points', projected_stat=20.0, f_ewm3=31.0, b2b=1, opp_b2b=1)
    for p, m, s, lg in rows:
        assert cal_blend.cal_prob(p, m, s, lg) == cal_blend.cal_prob(p, m, s, lg, ctx=feat)

def test_shadow_equals_adjust_when_live(tmp_path):
    P = json.load(open(mt.PARAMS)); path = str(tmp_path / 'p.json')
    ctx = dict(market='PROP:player_points', projected_stat=20.0, f_ewm3=26.0, b2b=1, opp_b2b=0)
    assert mt.adjust(.6, 'over', 'nba', ctx) is None and mt.shadow('nba_form_ewm3', .6, 'over', ctx) is not None   # off: adjust None, shadow works
    P['terms']['nba_form_ewm3']['live'] = True; json.dump(P, open(path, 'w'))
    assert mt.adjust(.6, 'over', 'nba', ctx, path=path) == mt.shadow('nba_form_ewm3', .6, 'over', ctx, path=path)
    assert mt.shadow('nba_form_ewm3', .6, 'over', dict(market='x'), path=path) is None   # no f_ewm3 -> unavailable

def test_all_shipped_terms_stay_off():
    assert all(c['live'] is False for c in json.load(open(mt.PARAMS))['terms'].values())

# ---- parity with Matchup Engineer's research frames (skipped if the scratch pickles are absent) ----
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'research', 'matchup_features')

@pytest.mark.skipif(not os.path.exists(f'{D}/scratch_features.pkl') or not os.path.exists(f'{D}/scratch_player_games.pkl'), reason='research pickles absent')
def test_parity_with_research_frames():
    pd = pytest.importorskip('pandas'); sys.path.insert(0, D)
    from p2_form import build, NBA
    lg = mf.get_logs()
    F = pd.read_pickle(f'{D}/scratch_features.pkl').drop_duplicates(['player', 'pt_date', 'event_id']).sample(300, random_state=1)
    for r in F.itertuples():
        f = mf.features(r.player, r.event_id, r.market, r.start_utc, lg)
        for k in ('b2b', 'opp_b2b'):
            a = getattr(r, k); assert (pd.isna(a) and f[k] is None) or a == f[k], (r.player, r.pt_date, k)
    pg = pd.read_pickle(f'{D}/scratch_player_games.pkl').sort_values(['name', 'date'])
    x, _ = build(pd.read_pickle(f'{D}/scratch_calib_nba_dabble.pkl').sample(250, random_state=2), pg, NBA)
    for r in x.itertuples():
        f = mf.features(r.player, r.event_id, r.market, r.start_utc, lg)
        assert (pd.isna(r.f_ewm3) and f['f_ewm3'] is None) or math.isclose(r.f_ewm3, f['f_ewm3'], rel_tol=1e-9), (r.player, r.pt_date)
