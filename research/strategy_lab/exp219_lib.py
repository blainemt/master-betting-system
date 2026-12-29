"""Exp 219 shared helpers (spec exp219_SPEC.md). PAPER, read-only. Builds on frozen exp217_lib / exp218_lib."""
import os, sys, re, json, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, pandas as pd
import exp217_lib as L, exp217_retro as R, exp218_lib as M
SER = {'KXNCAAMBTOTAL': ('cbb', 'total'), 'KXNCAAMBSPREAD': ('cbb', 'spread'), 'KXNCAAMBGAME': ('cbb', 'moneyline'), 'KXNHLPTS': ('nhl', 'player_points'),
       'KXNBAREB': ('nba', 'player_rebounds'), 'KXNBA3PT': ('nba', 'player_threes'), 'KXNBAPTS': ('nba', 'player_points'), 'KXNBAAST': ('nba', 'player_assists')}
D8 = '2026-12-08'
def picked():
    """unique (ticker, side) legs that are on a real placed ticket (latest leg_grades row per ticket), with side_ask."""
    rows = L.combos(); latest = L.lg_latest(rows); legs = collections.OrderedDict(); srcs = collections.defaultdict(set); msrc = collections.defaultdict(set)
    for t, r in latest.items():
        for l in r['legs']:
            if l['outcome'] not in ('hit', 'miss'): continue
            k = (l['market_ticker'], l['side']); legs.setdefault(k, l)
            if l.get('model_source'): msrc[k].add(re.sub(r'\s.*|\(.*', '', str(l['model_source']))[:40])
            for p in (r.get('placement_sources') or []):
                parts = p['name'].split('/'); srcs[k].add('/'.join(parts[1:3]) if len(parts) > 2 else p['name'])
    rows2 = []
    for (tk, side), l in legs.items():
        a = l.get('side_ask')
        if a is None: continue
        ser = tk.split('-')[0]; sp, fam = SER.get(ser, (l.get('sport_from_series'), None)); sp = 'cbb' if sp == 'ncaab' else sp
        rows2.append(dict(ticker=tk, side=side, series=ser, sport=sp, fam=fam, y=1.0 if l['outcome'] == 'hit' else 0.0, ask=float(a), legdate=L.tkdate(tk), game=M.gk(tk),
                          model_sources=sorted(msrc[(tk, side)]), placement_dirs=sorted(srcs[(tk, side)])))
    d = pd.DataFrame(rows2); d['e'] = d.y - d.ask - L.fee(d.ask); return d
def pool(dmin, dmax, scout_dec8=False):
    d = M.load_tr(dmin, dmax, scout_dec8=scout_dec8)
    if len(d): d['game'] = [M.gk(t) for t in d.ticker]; d['sport'] = d.sport.map(lambda s: 'cbb' if s == 'ncaab' else s)
    return d
def band05(a): return np.floor(np.round(a * 20, 6)) / 20
def stratum(d, with_date=False):
    z = list(zip(d.sport.fillna('?'), d.fam.fillna('?'), d.side, [f'{b:.2f}' for b in band05(d.ask.values)]))
    return [(a, b, c, e, dt) for (a, b, c, e), dt in zip(z, d.legdate)] if with_date else z
def lift(P, K, label, min_skip=3, with_date=False):
    """matched lift = sum_s n_s (e_picked_s - e_skip_s) / sum_s n_s over strata with >= 1 picked and >= min_skip skipped. Game-clustered bootstrap."""
    P = P.copy(); K = K.copy(); P['s'] = stratum(P, with_date); K['s'] = stratum(K, with_date)
    cnt = K.groupby('s').size(); valid = {s for s, n in cnt.items() if n >= min_skip} & set(P.s)
    Pv = P[P.s.isin(valid)]; Kv = K[K.s.isin(valid)]
    base = dict(label=label, picked_legs_all=int(len(P)), picked_matched=int(len(Pv)), picked_unmatched=int(len(P) - len(Pv)), skipped_matched=int(len(Kv)),
                picked=L.idea56(Pv), strata=len(valid))
    if len(Pv) == 0: return dict(base, note='no matched strata')
    ug = pd.unique(pd.concat([Pv.game, Kv.game])); gi = {g: i for i, g in enumerate(ug)}; G = len(ug)
    labs = sorted(valid, key=str); li = {s: i for i, s in enumerate(labs)}; S = len(labs)
    A = np.zeros((G, S, 4))
    for g, s, e in zip(Pv.game, Pv.s, Pv.e): A[gi[g], li[s], 0] += e; A[gi[g], li[s], 1] += 1
    for g, s, e in zip(Kv.game, Kv.s, Kv.e): A[gi[g], li[s], 2] += e; A[gi[g], li[s], 3] += 1
    def f(X):
        T = X.sum(0); ok = (T[:, 1] > 0) & (T[:, 3] > 0)
        if not ok.any(): return np.nan
        n = T[ok, 1]; return float(np.sum(n * (T[ok, 0] / n - T[ok, 2] / T[ok, 3])) / n.sum())
    pt = f(A); rng = np.random.default_rng(L.SEED); bs = []
    for _ in range(L.B):
        v = f(A[rng.integers(0, G, G)])
        if v == v: bs.append(v)
    bs = np.array(bs); ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))] if len(bs) else [np.nan, np.nan]
    st = collections.defaultdict(lambda: [0, 0.0, 0, 0.0])
    for s, n in Pv.groupby('s').size().items(): st[s][0] = int(n)
    for s, e in Pv.groupby('s').e.mean().items(): st[s][1] = float(e)
    for s, n in Kv.groupby('s').size().items(): st[s][2] = int(n)
    for s, e in Kv.groupby('s').e.mean().items(): st[s][3] = float(e)
    by = collections.defaultdict(lambda: [0.0, 0])
    for s, v in st.items(): by[f'{s[0]}|{s[1]}'][0] += v[0] * (v[1] - v[3]); by[f'{s[0]}|{s[1]}'][1] += v[0]
    base.update(lift_pp=L.pp(pt), CI95_pp=[L.pp(ci[0]), L.pp(ci[1])], p_one_sided_gt0=round(float(max(np.mean(bs <= 0), 1 / (L.B + 1))), 4),
                picked_e_matched_pp=L.pp(Pv.e.mean()), skipped_e_matched_pp=L.pp(Kv.e.mean()), picked_hit=round(float(Pv.y.mean()), 4), skipped_hit=round(float(Kv.y.mean()), 4),
                picked_mean_ask=round(float(Pv.ask.mean()), 4), skipped_mean_ask=round(float(Kv.ask.mean()), 4),
                by_market={k: dict(lift_pp=L.pp(v[0] / v[1]), picked_n=int(v[1])) for k, v in by.items()},
                by_stratum={f'{s[0]}|{s[1]}|{s[2]}|{s[3]}': dict(picked_n=v[0], picked_e_pp=L.pp(v[1]), skipped_n=v[2], skipped_e_pp=L.pp(v[3])) for s, v in st.items() if v[0] >= 10})
    return base
