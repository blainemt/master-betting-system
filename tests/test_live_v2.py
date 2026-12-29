import json, os, subprocess, sys
from research.model_v2 import live_v2 as V
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_blend_endpoints_and_midpoint():
    assert abs(V.blend(.9, .6, 1) - .9) < 1e-9
    assert abs(V.blend(.9, .6, 0) - .6) < 1e-9
    assert .6 < V.blend(.9, .6, .5) < .9
    assert V.blend(.9, None, .5) == .9


def test_shipped_defaults():
    P = V.params()
    assert P['default'] == {'prop': 'v2', 'game_line': 'v2'}
    assert P['prop']['w'] == .5 and P['game_line']['total']['w'] == 0.0


def test_totals_use_mid_not_pace():
    # SAC@LAC over 240.5 at 80 pts, 34 min left: v1 pace model said ~.71-.77, market .47
    r = dict(stat='KXNBATOTAL', strike=240.5, cur=80, rem_game=34, margin=16, pre_total=226.5, pre_spread_home=5.5, ticker='KXNBATOTAL-26OCT21SACLAC-241')
    assert V.game_line_est(r, 'LAC') > .65
    assert abs(V.game_line_v2(r, 'LAC', .47) - .47) < 1e-9


def test_q4_blowout_margin_falls_back_to_mid():
    r = dict(stat='KXNBASPREAD', strike=27.5, cur=32, rem_game=11.4, margin=32, pre_total=233.5, pre_spread_home=6.5, ticker='KXNBASPREAD-26OCT21GSWLAL-LAL28')
    assert abs(V.game_line_v2(r, 'LAL', .565) - .565) < 1e-9
    r2 = dict(r, rem_game=30)  # first half keeps the v1 margin model
    assert V.game_line_v2(r2, 'LAL', .565) == V.game_line_est(r2, 'LAL')


def test_selector_replay_never_breaks_rules():
    sys.path.insert(0, ROOT)
    from research.live_snipe import select_combo as S
    from engine import parlay_rules
    path = os.path.join(ROOT, 'data/live_snipe/scans_2026-10-21.jsonl')
    if not os.path.exists(path): return
    C = S.candidates_replay(path, '2026-10-21T20:22')
    legs = [S.to_leg(x) for x in C if x.get('ask') and 0 < x['ask'] < .995]
    res = parlay_rules.select(legs, target_payout=1000, stake=10)
    assert not res['feasible']  # $1k is not reachable with >=89% legs
    for l in res['legs']:
        assert l['p'] >= .89 and 0 < l['ask'] <= .90
        assert l['p'] - l['ask'] <= .15 + 1e-12
