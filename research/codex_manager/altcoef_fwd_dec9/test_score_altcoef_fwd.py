"""Synthetic tests for score_altcoef_fwd.py (no real data, no network). Run: python3 -m pytest -q test_score_altcoef_fwd.py"""
import datetime as dt, json, os, random, sys, tempfile
import pytest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score_altcoef_fwd as S

PT = S.PT

def row(ticker, side, tip, logged, ask=0.8, sport='nba', game='g1', team='AAA', model_p=0.8, fee=0.01, player='P Q', market='player_points'):
    return dict(sport=sport, ticker=ticker, side=side, tip=tip, logged_at=logged, ask=ask, fee=fee, model_p=model_p, game_id=game, team=team,
                player=player, market=market, model_generated='x')

def write_log(path, rows):
    with open(path, 'w') as f:
        for r in rows: f.write(json.dumps(r) + '\n')

def test_last_pre_tip_snapshot_and_filters(tmp_path):
    p = tmp_path / 'log.jsonl'
    tip = '2026-12-10T19:00:00-08:00'
    write_log(p, [
        row('T1', 'yes', tip, '2026-12-09T20:00:00-08:00', ask=0.70),     # early (~23h): must lose to the later one
        row('T1', 'yes', tip, '2026-12-10T18:00:00-08:00', ask=0.85),     # LAST pre-tip -> keep
        row('T1', 'yes', tip, '2026-12-10T19:30:00-08:00', ask=0.99),     # after tip -> ignored
        row('T2', 'yes', tip, '2026-12-10T10:00:00-08:00', ask=None),     # no ask
        row('T3', 'yes', tip, '2026-12-10T10:00:00-08:00', ask=1.0),      # not a real ask
        row('T4', 'no', '2026-12-08T19:00:00-08:00', '2026-12-08T10:00:00-08:00'),   # tip before Dec 9 00:00 PT
        row('T5', 'no', tip, '2026-12-10T10:00:00-08:00', sport='nfl'),   # sport not in scope
    ])
    legs = S.load_legs(str(p))
    assert set(legs) == {('T1', 'yes')} and legs[('T1', 'yes')]['ask'] == 0.85

def test_settled_set_binary_only_and_no_values(tmp_path):
    p = tmp_path / 'res.jsonl'
    p.write_text('\n'.join(json.dumps(x) for x in [dict(ticker='A', result='yes'), dict(ticker='B', result='no'), dict(ticker='C', result='scalar'),
                                                   dict(ticker='D', result='void')]) + '\n')
    s = S.settled_set(str(p))
    assert s == {'A', 'B'} and isinstance(s, set)

def test_holm_known_values():
    adj = S.holm([0.01, 0.04, 0.03, None, None, None, None, None])
    # m=8: sorted p .01,.03,.04 -> 8*.01=.08, 7*.03=.21, 6*.04=.24 (monotone)
    assert adj[0] == pytest.approx(0.08) and adj[2] == pytest.approx(0.21) and adj[1] == pytest.approx(0.24)
    assert all(a == 1.0 for a in adj[3:])
    assert S.holm([0.2, 0.01]) == [pytest.approx(0.2), pytest.approx(0.02)]

def test_clustered_ci_detects_clear_shift_and_not_null():
    rng = random.Random(1)
    games = [f'g{i // 5}' for i in range(300)]
    est, lo, hi, p = S.clustered_ci([-0.2 + rng.gauss(0, 0.1) for _ in games], games)
    assert hi < 0 and p < 0.01
    est, lo, hi, p = S.clustered_ci([rng.gauss(0, 0.1) for _ in games], games)
    assert lo < 0 < hi and p > 0.05

def test_clustering_widens_ci():
    rng = random.Random(2)
    games_ind = [f'g{i}' for i in range(200)]
    games_cl = [f'g{i // 20}' for i in range(200)]
    v = [rng.gauss(0, 1) for _ in range(200)]
    w_ind = S.clustered_ci(v, games_ind)[2] - S.clustered_ci(v, games_ind)[1]
    w_cl = S.clustered_ci(v, games_cl)[2] - S.clustered_ci(v, games_cl)[1]
    assert w_cl > w_ind

def mkrows(n, ask=0.8, fee=0.02, p_cand=0.9, p_iso=0.8, per_game=5, side='yes', seg='prospective', start=0):
    return [dict(id=f'T{start+i}:{side}', ticker=f'T{start+i}', side=side, sport='nba', game=f'nba:g{(start+i)//per_game}', tip=f'2026-12-{11 + ((start+i)//per_game) % 5:02d}T19:00:00-08:00',
                 seg=seg, ask=ask, fee=fee, model_p=0.8, p_cand=p_cand, p_iso=p_iso, term='nba_b2b') for i in range(n)]

def test_test_stats_arithmetic():
    rows = mkrows(10, ask=0.8, fee=0.02, per_game=2)
    y = {r['id']: (i < 8) for i, r in enumerate(rows)}   # 8 wins of 10
    t = S.test_stats(rows, y)
    assert t['n_legs'] == 10 and t['n_games'] == 5
    assert t['hit'] == pytest.approx(0.8) and t['hit_minus_ask'] == pytest.approx(0.0)
    pnl = 8 * (1 - 0.8 - 0.02) + 2 * (-0.8 - 0.02); assert t['roi_per_dollar'] == pytest.approx(pnl / (10 * 0.82))
    # candidate .9 vs ask .8 with 80% hit: candidate log-loss is worse than ask's
    assert t['d_ll_vs_ask']['est'] == pytest.approx(0.8 * (-S.math.log(.9)) + 0.2 * (-S.math.log(.1)) - (0.8 * (-S.math.log(.8)) + 0.2 * (-S.math.log(.2))))
    assert t['d_brier_vs_iso']['est'] > 0

def fake_candidate_factory(p_good):
    def cand(feat, factor, r, tip):
        return dict(p_cand=p_good(r), p_iso=r['model_p'], term='nba_b2b', asof='x'), None
    return cand

def synth_world(tmp_path, planted_edge, n_games=120, per_game=6, seed=3):
    """Prospective NBA legs: truth prob 0.9 when edge planted (ask .8, candidate .9) else truth = ask."""
    rng = random.Random(seed); rows = []; res = []
    for g in range(n_games):
        day = 11 + g % 4
        for k in range(per_game):
            tk = f'TK{g}_{k}'
            win = rng.random() < (0.9 if planted_edge else 0.8)
            rows.append(row(tk, 'yes', f'2026-12-{day:02d}T19:00:00-08:00', f'2026-12-{day:02d}T10:00:00-08:00', ask=0.8, game=f'G{g}', model_p=0.8))
            res.append(dict(ticker=tk, result='yes' if win else 'no'))
    write_log(tmp_path / 'log.jsonl', rows)
    (tmp_path / 'res.jsonl').write_text('\n'.join(json.dumps(x) for x in res) + '\n')
    return str(tmp_path / 'log.jsonl'), str(tmp_path / 'res.jsonl')

@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    led = tmp_path / 'ledger'; led.mkdir()
    monkeypatch.setattr(S, 'LEDGER_DIR', str(led))
    monkeypatch.setattr(S, 'HERE', str(tmp_path))
    (tmp_path / 'PREREG_A2.md').write_text('prereg')
    monkeypatch.setattr(S, 'git_committed_clean', lambda p: (True, 'ok'))
    monkeypatch.setattr(S, 'RESULTS', str(tmp_path / 'res.jsonl'))
    return tmp_path

def run_register_score(sandbox, monkeypatch, planted):
    log, res = synth_world(sandbox, planted)
    monkeypatch.setattr(S, 'candidate', fake_candidate_factory(lambda r: 0.9))
    legs = S.load_legs(log); settled = S.settled_set(res)
    assert S.register('A2', S.Features(), now=dt.datetime(2026, 12, 20, 9, 0, tzinfo=PT), legs=legs, settled=settled) == 0
    out = S.score('A2', S.Features(), legs=legs, settled=settled, results_path=res, require_git=False)
    return out

def test_end_to_end_planted_edge_passes(sandbox, monkeypatch):
    out = run_register_score(sandbox, monkeypatch, planted=True)
    t = [x for x in out['tests'] if x['side'] == 'yes' and x['segment'] == 'prospective'][0]
    assert t['status'] == 'SCORED' and t["n_legs"] == 720 and t["n_games"] == 120
    assert t['d_ll_vs_ask']['hi'] < 0 and t['verdict'] in ('PASS', 'INCONCLUSIVE')   # Holm x8 is deliberately conservative
    no = [x for x in out['tests'] if x['side'] == 'no']
    assert not no or no[0]['status'] in ('NO_LEGS', 'INSUFFICIENT_SIDE')

def test_end_to_end_null_is_not_pass(sandbox, monkeypatch):
    out = run_register_score(sandbox, monkeypatch, planted=False)
    t = [x for x in out['tests'] if x['side'] == 'yes' and x['segment'] == 'prospective'][0]
    assert t['verdict'] in ('FAIL', 'INCONCLUSIVE')

def test_one_look_per_factor(sandbox, monkeypatch):
    out = run_register_score(sandbox, monkeypatch, planted=True)
    S.finish_score('A2', out)                          # writes SCORED row to the ledger
    assert S.score('A2', S.Features(), legs={}, settled=set(), require_git=False) == 2   # second look refused
    assert S.register('A2', S.Features(), now=dt.datetime(2026, 12, 21, tzinfo=PT), legs={}, settled=set()) == 2

def test_refuse_without_prereg_commit(sandbox, monkeypatch):
    monkeypatch.setattr(S, 'git_committed_clean', lambda p: (False, 'modified since last commit'))
    assert S.register('A2', S.Features(), legs={}, settled=set()) == 2
    assert S.score('A2', S.Features(), legs={}, settled=set()) == 2

def test_refuse_without_registered_look(sandbox):
    assert S.score('A2', S.Features(), legs={}, settled=set(), require_git=False) == 2

def test_refuse_when_ledger_not_committed(sandbox, monkeypatch):
    log, res = synth_world(sandbox, True)
    monkeypatch.setattr(S, 'candidate', fake_candidate_factory(lambda r: 0.9))
    legs = S.load_legs(log); settled = S.settled_set(res)
    assert S.register('A2', S.Features(), now=dt.datetime(2026, 12, 20, tzinfo=PT), legs=legs, settled=settled) == 0
    calls = []
    def g(p): calls.append(os.path.basename(p)); return (not p.endswith('.jsonl'), 'untracked')
    monkeypatch.setattr(S, 'git_committed_clean', g)
    monkeypatch.setattr(S, 'sha256_file', lambda p: json.load(open(S.ledger_path('A2')))['prereg_sha256'])
    assert S.score('A2', S.Features(), legs=legs, settled=settled, results_path=str(sandbox / 'res.jsonl')) == 2
    # and outcomes were never opened
    monkeypatch.setattr(S, 'load_outcomes', lambda *a, **k: (_ for _ in ()).throw(AssertionError('outcomes read before checks')))
    assert S.score('A2', S.Features(), legs=legs, settled=settled, results_path=str(sandbox / 'res.jsonl')) == 2

def test_needs_forward_data_counts_only_and_no_outcome_read(sandbox, monkeypatch, capsys):
    log, res = synth_world(sandbox, True, n_games=10, per_game=3)   # 30 legs < 150
    monkeypatch.setattr(S, 'candidate', fake_candidate_factory(lambda r: 0.9))
    monkeypatch.setattr(S, 'load_outcomes', lambda *a, **k: (_ for _ in ()).throw(AssertionError('outcome read')))
    legs = S.load_legs(log); settled = S.settled_set(res)
    rc = S.register('A2', S.Features(), now=dt.datetime(2026, 12, 20, tzinfo=PT), legs=legs, settled=settled)
    out = capsys.readouterr().out
    assert rc == 3 and out.startswith('NEEDS_FORWARD_DATA altcoef_fwd_dec9_A2') and 'legs=30' in out
    assert not os.path.exists(S.ledger_path('A2'))      # nothing registered

def test_manifest_tamper_refused(sandbox, monkeypatch):
    log, res = synth_world(sandbox, True)
    monkeypatch.setattr(S, 'candidate', fake_candidate_factory(lambda r: 0.9))
    legs = S.load_legs(log); settled = S.settled_set(res)
    S.register('A2', S.Features(), now=dt.datetime(2026, 12, 20, tzinfo=PT), legs=legs, settled=settled)
    m = json.load(open(S.manifest_path('A2'))); m['ids'] = m['ids'][:-1]; json.dump(m, open(S.manifest_path('A2'), 'w'))
    assert S.score('A2', S.Features(), legs=legs, settled=settled, results_path=str(sandbox / 'res.jsonl'), require_git=False) == 2

def test_factors_without_frozen_candidate_never_eligible(monkeypatch):
    legs = {('T', 'yes'): row('T', 'yes', '2026-12-11T19:00:00-08:00', '2026-12-11T10:00:00-08:00')}
    for f in ('A1', 'A4'):
        rows, why = S.build_sample(legs, {'T'}, S.Features(), f)
        assert rows == [] and why == {'no frozen candidate for sport': 1}
    rows, why = S.build_sample({('T', 'yes'): row('T', 'yes', '2026-12-11T19:00:00-08:00', '2026-12-11T10:00:00-08:00', sport='ncaab')}, {'T'}, S.Features(), 'A2')
    assert rows == []

def test_segments():
    assert S.segment(dt.datetime(2026, 12, 9, 19, tzinfo=PT)) == 'dec9'
    assert S.segment(dt.datetime(2026, 12, 10, 13, 59, tzinfo=PT)) == 'dec10_precutoff'
    assert S.segment(dt.datetime(2026, 12, 10, 14, 0, tzinfo=PT)) == 'prospective'

def make_nhl_sched(d, days):
    os.makedirs(d, exist_ok=True)
    gw = [dict(date=dd, games=[dict(gameType=2, gameScheduleState='OK', homeTeam=dict(abbrev=h), awayTeam=dict(abbrev=a)) for h, a in gm]) for dd, gm in days.items()]
    json.dump(dict(gameWeek=gw), open(os.path.join(d, 'w.json'), 'w'))

def test_nhl_b2b_asof_uses_previous_et_day_only(tmp_path, monkeypatch):
    d = str(tmp_path / 'sched'); monkeypatch.setattr(S, 'NHL_SCHED_DIR', d)
    make_nhl_sched(d, {'2026-12-09': [('NJD', 'WSH')], '2026-12-10': [('EDM', 'WSH'), ('SEA', 'CGY')], '2026-12-11': [('NJD', 'EDM')]})
    f = S.Features(); tip = dt.datetime(2026, 12, 10, 17, 0, tzinfo=PT)   # = 20:00 ET Dec 10
    r = dict(team='WSH')
    out, why = f.nhl_features(r, tip); assert out['b2b'] == 1 and out['asof'] == '2026-12-10'
    assert f.nhl_features(dict(team='SEA'), tip)[0]['b2b'] == 0
    assert f.nhl_features(dict(team='NJD'), tip)[0] is None            # NJD not scheduled Dec 10
    # a game on Dec 11 must never make Dec 10 look like a b2b day for the Dec 10 game
    assert f.nhl_features(dict(team='EDM'), tip)[0]['b2b'] == 0
    out, why = f.nhl_features(r, dt.datetime(2026, 12, 20, 17, tzinfo=PT)); assert out is None and 'missing' in why

def test_candidate_nba_missing_features_not_zero(monkeypatch):
    f = S.Features()
    monkeypatch.setattr(S, 'PARAMS_SHA', S.PARAMS_SHA)
    f.nba_features = lambda r: (dict(b2b=None, opp_b2b=0, f_ewm3=None, n_form=0, asof='x'), None)
    c, why = S.candidate(f, 'A2', dict(sport='nba', model_p=0.8, side='yes'), dt.datetime(2026, 12, 11, tzinfo=PT))
    assert c is None and why == 'b2b unavailable'
    f.nba_projection = lambda r: 12.0
    c, why = S.candidate(f, 'A3', dict(sport='nba', model_p=0.8, side='yes'), dt.datetime(2026, 12, 11, tzinfo=PT))
    assert c is None and why == 'needs >=3 prior box scores'

def test_frozen_terms_shadow_matches_formula():
    """p_iso == p_cand when the feature is neutral; b2b over penalised for NHL (frozen coefficient -0.256)."""
    f = S.Features(); mt = f.terms()
    base = mt.shadow('nhl_b2b_side', 0.7, 'over', dict(b2b=0)); b2b = mt.shadow('nhl_b2b_side', 0.7, 'over', dict(b2b=1))
    assert b2b < base
    assert mt.shadow('nba_form_ewm3', 0.7, 'over', dict(projected_stat=10, f_ewm3=10)) == pytest.approx(
        mt.shadow('nba_form_ewm3', 0.7, 'over', dict(projected_stat=3, f_ewm3=3)))
