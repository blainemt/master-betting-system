#!/usr/bin/env python3
"""Exp 272 (IDEA-329): season-to-date CBB total drift vs far NO total rungs. Spec exp272_SPEC_idea329_drift.md. PAPER, read-only.
  python3 research/strategy_lab/exp272_drift.py retro     IN-SAMPLE on exp267_data/ladders.json -> exp272_retro.json
  python3 research/strategy_lab/exp272_drift.py forward   reads exp270_forward/frozen.jsonl READ-ONLY (tip >= 2026-12-10) -> exp272_forward/score_log.jsonl, LOOK.json (one look: 14 dates AND 150 games)"""
import os, sys, json, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp265_cbb_ml_resid as E65
X = E65.X; PT = E65.PT; ROOT = E65.ROOT; SEED = 20261209; FWD0 = '2026-12-10'
def drift_fn():
    g = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'games.parquet'), columns=['game_id', 'season', 'final', 'game_day', 'home_score', 'away_score']); g = g[(g.season == 2027) & (g.final == True)]
    c = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'closing_lines.parquet'), columns=['game_id', 'season', 'book', 'total']); c = c[(c.season == 2027) & (c.book == 'DraftKings') & c.total.notna()].drop_duplicates('game_id')
    m = g.merge(c[['game_id', 'total']], on='game_id'); m['r'] = m.home_score + m.away_score - m.total; m = m.sort_values('game_day')
    def f(d):
        s = m[m.game_day < d]; return (float(s.r.mean()), len(s)) if len(s) >= 200 else (None, len(s))
    return f
def dif(A, B_, lab):
    if len(A) < 3 or len(B_) < 3: return dict(label=lab, n_a=len(A), n_b=len(B_), note='too few')
    d, ci = X.boot_diff([x['e'] for x in A], [x['game'] for x in A], [x['e'] for x in B_], [x['game'] for x in B_]); return dict(label=lab, n_a=len(A), n_b=len(B_), games_a=len({x['game'] for x in A}), games_b=len({x['game'] for x in B_}), diff_c=X.pp(d), CI95_game=[X.pp(ci[0]), X.pp(ci[1])])
def mean(A, lab):
    if len(A) < 3: return dict(label=lab, n=len(A), note='too few')
    mu, ci = X.boot_mean([x['e'] for x in A], [x['game'] for x in A]); dd = sorted({x['legdate'] for x in A})
    return dict(label=lab, n=len(A), n_games=len({x['game'] for x in A}), date_min=dd[0], date_max=dd[-1], n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT', mean_e_c=X.pp(mu), CI95_game=[X.pp(ci[0]), X.pp(ci[1])], mean_ask=round(float(np.mean([x['ask'] for x in A])), 4))
def slope(A, lab):
    if len({round(x['drift'], 6) for x in A}) < 3: return dict(label=lab, n=len(A), note='not testable (<3 distinct drift values)')
    xs = np.array([x['drift'] for x in A]); ys = np.array([x['e'] for x in A]); gs = np.array([x['game'] for x in A]); M = np.column_stack([np.ones(len(xs)), xs]); b = np.linalg.lstsq(M, ys, rcond=None)[0][1]
    ug = np.unique(gs); idx = {g: np.where(gs == g)[0] for g in ug}; rng = np.random.default_rng(SEED); bs = []
    for _ in range(2000):
        ix = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))]); bs.append(np.linalg.lstsq(M[ix], ys[ix], rcond=None)[0][1])
    return dict(label=lab, n=len(A), n_games=len(ug), slope_c_per_pt=X.pp(b), CI95_game=[X.pp(np.percentile(bs, 2.5)), X.pp(np.percentile(bs, 97.5))], drift_range=[round(float(xs.min()), 3), round(float(xs.max()), 3)])
def run(rows, cov):
    """rows: (code, date, T, quotes)"""
    import settle_status as SS
    f = drift_fn(); res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    need = sorted({tk for c, d, T, q in rows for tk, (b, a, x) in q.items() if abs(x - T) >= 8 and tk not in res and tk not in voids})
    if need: SS.settle_status(need, res=res, voids=voids, label='exp272')
    legs = []; dr = {}
    for code, d, T, q in rows:
        dv, n = f(d); dr[d] = (dv, n)
        if dv is None: cov['no_drift_lt200_games'] += 1; continue
        if dv == 0: cov['drift_zero_untagged'] += 1; continue
        for tk, (b, a, x) in q.items():
            dist = x - T
            if abs(dist) < 8: continue
            r = res.get(tk)
            if r not in ('yes', 'no'): cov['far_unsettled_or_void_excluded'] += 1; continue
            ask, bid = 1 - b, 1 - a; mid = (ask + bid) / 2
            if not (0 < bid < ask < 1 and 0.03 < mid < 0.97): continue
            y = 1.0 if r == 'no' else 0.0; tail = 'above' if dist > 0 else 'below'
            legs.append(dict(e=X.e_leg(y, ask), ask=ask, game=code, legdate=d, tail=tail, drift=dv, tag='TOWARD' if np.sign(dist) == np.sign(dv) else 'AWAY'))
    o = dict(coverage=dict(cov), drift_by_date={d: dict(drift=None if v[0] is None else round(v[0], 3), n_games=v[1]) for d, v in sorted(dr.items())})
    sg = collections.Counter(np.sign(v[0]) for v in dr.values() if v[0]); o['drift_sign_dates'] = {str(int(k)): v for k, v in sg.items()}
    A = [x for x in legs if x['tag'] == 'AWAY']; T_ = [x for x in legs if x['tag'] == 'TOWARD']
    o['PRIMARY_AWAY_minus_TOWARD'] = dict(**dif(A, T_, 'AWAY - TOWARD'), **{k: v for k, v in mean(legs, 'all').items() if k in ('n_games', 'date_min', 'date_max', 'n_days', 'flag')})
    for tail in ('above', 'below'):
        for tag in ('TOWARD', 'AWAY'): o[f'{tail}_T_NO_{tag}'] = mean([x for x in legs if x['tail'] == tail and x['tag'] == tag], f'{tail}-T NO {tag}')
    both = sg.get(1.0, 0) >= 3 and sg.get(-1.0, 0) >= 3
    for tail in ('above', 'below'): o[f'slope_{tail}_T_NO_e_on_drift'] = slope([x for x in legs if x['tail'] == tail], tail) if both else dict(note='not testable: both drift signs not present on >=3 dates each', sign_dates=o['drift_sign_dates'])
    o['cells'] = 7; o['n_dates'] = len({x['legdate'] for x in legs}); o['n_games'] = len({x['game'] for x in legs}); return o
def retro():
    L = json.load(open(os.path.join(H, 'exp267_data', 'ladders.json')))['events']; cov = collections.Counter(); rows = []
    for c, e in L.items():
        if 'total' not in e: cov['no_total_fit'] += 1; continue
        rows.append((c, e['date'], e['total']['T'], e['total']['quotes']))
    o = dict(ts=datetime.datetime.now(PT).isoformat(timespec='seconds'), label='RETRO IN-SAMPLE (Exp 267 ladders, Dec 1-9)', **run(rows, cov)); json.dump(o, open(os.path.join(H, 'exp272_retro.json'), 'w'), indent=1, default=float); print(json.dumps(o, default=float, indent=0))
def forward():
    d = os.path.join(H, 'exp272_forward'); os.makedirs(d, exist_ok=True); fp = os.path.join(H, 'exp270_forward', 'frozen.jsonl'); today = datetime.datetime.now(PT).strftime('%Y-%m-%d'); cov = collections.Counter()
    out = dict(ts=datetime.datetime.now(PT).isoformat(timespec='seconds'), label='FORWARD (exp270 ledger read-only)')
    if not os.path.exists(fp): out['note'] = 'exp270_forward/frozen.jsonl not present yet'
    else:
        best = {}
        for ln in open(fp):
            j = json.loads(ln)
            if j.get('dry') or j['tip_date_pt'] < FWD0 or j['tip_date_pt'] >= today: continue
            if not j.get('frozen_before_tip', False): cov['not_frozen_before_tip'] += 1; continue
            if j['event'] not in best or j['observed_at'] > best[j['event']]['observed_at']: best[j['event']] = j
        out.update(run([(c, j['tip_date_pt'], j['T'], j['quotes']) for c, j in best.items()], cov))
        gate = out['n_dates'] >= 14 and out['n_games'] >= 150; out['gate_met'] = gate
        if gate and not os.path.exists(os.path.join(d, 'LOOK.json')):
            p = out['PRIMARY_AWAY_minus_TOWARD']; out['verdict'] = 'KILL' if p['diff_c'] <= 0 else ('KEEP' if p['CI95_game'][0] > 0 else 'INCONCLUSIVE'); json.dump(out, open(os.path.join(d, 'LOOK.json'), 'w'), indent=1, default=float)
    open(os.path.join(d, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float)[:3000])
if __name__ == '__main__': dict(retro=retro, forward=forward)[sys.argv[1]]()
