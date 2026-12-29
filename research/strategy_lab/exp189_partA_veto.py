"""Exp 189 Part A: IDEA-245 veto test on the Exp 188 join, rebuilt on refreshed U1 (Nov 6-Dec 3). Spec exp189_SPEC_exploratory.md (hash-locked before this script ran). Read-only sqlite, no network."""
import os, sys, re, json, math, time, sqlite3, datetime as dt, collections
import numpy as np, pandas as pd
SD = '/workspace/master-betting/research/strategy_lab'; sys.path.insert(0, SD)
import exp188_lib_join as J
SEED = 245; B = 2000; t0 = time.time()
OUT = dict(spec_sha256=open(f'{SD}/exp189_SHA256_spec.txt').read().split()[0], seed=SEED, B=B)
D = pd.read_pickle('/workspace/exp189_work/u1_D.pkl'); D = D[D.blk == 'props'].copy(); D['stat'] = [J.STATMAP.get((lg, f)) for lg, f in zip(D.lg, D.fam)]
OUT['u1_rows_props'] = int(len(D)); OUT['u1_props_date_min'] = D.day.min(); OUT['u1_props_date_max'] = D.day.max(); D = D[D.stat.notna()].copy()
TK = J.load_ticks(); D['T'] = [TK[t][0] for t in D.ticker]; D['S'] = [TK[t][1] for t in D.ticker]; D['cts'] = [TK[t][2] for t in D.ticker]
ev = J.load_events(); codes = {'nba': set(), 'nhl': set()}; byk = collections.defaultdict(list)
for (lg, eid), v in ev.items(): codes[lg] |= {v['home'], v['away']}; byk[(lg, frozenset([v['home'], v['away']]))].append((v['start'], eid))
gm2ev = {}; gm_raw = {}
for (lg, gm), g in D.groupby(['lg', 'gm']):
    s = gm.split(':')[1][7:]; pr = J.split_pair(lg, s, codes[lg]); S = float(g.S.iloc[0])
    if not pr: continue
    cand = [e for e in byk.get((lg, frozenset(pr)), []) if e[0] and abs(e[0] - S) < 3 * 3600]
    if not cand: continue
    gm2ev[gm] = min(cand, key=lambda e: abs(e[0] - S))[1]
    for i in (2, 3, 4):
        if J.canon(lg, s[:i]) == pr[0] and J.canon(lg, s[i:]) == pr[1]: gm_raw[gm] = (s[:i], s[i:]); break
D['eid'] = D.gm.map(gm2ev); OUT['games_total'] = int(D.gm.nunique()); OUT['games_event_matched'] = int(D[D.eid.notna()].gm.nunique()); D = D[D.eid.notna()].copy()
c = sqlite3.connect(J.DB, uri=True, timeout=60); mk = tuple(sorted(set(J.STATMAP.values()))); qs = ",".join("'%s'" % m for m in mk)
def epoch(s): return dt.datetime.fromisoformat(s).timestamp()
q_rows = []
for (lg, eid), g in D.groupby(['lg', 'eid']):
    rr = c.execute(f"select source,market,player,selection,line,price,fetched_at,slot from line_snapshot where league=? and event_id=? and source in ('Pinnacle','Bovada','FanDuel') and market in ({qs})", (lg, eid)).fetchall()
    for r in rr: q_rows.append((lg, eid) + r)
Q = pd.DataFrame(q_rows, columns=['lg', 'eid', 'source', 'market', 'player', 'selection', 'line', 'price', 'fetched_at', 'slot'])
OUT['book_rows_read'] = int(len(Q)); OUT['book_rows_date_max'] = str(Q.fetched_at.max())
Q['t'] = [epoch(x) for x in Q.fetched_at]; Q['sel'] = Q.selection.str.lower(); Q = Q[Q.sel.isin(['over', 'under'])].copy(); Q['pk'] = [J.name_keys(n) for n in Q.player]
Q['kk'] = list(zip(Q.lg, Q.eid, Q.market, Q.source, Q.line.round(3))); idx = {k: g for k, g in Q.groupby('kk')}
seen = {}
for tk, g in D.groupby('ticker'):
    r0 = g.iloc[0]; lg, gm = r0.lg, r0.gm
    seg = r0.player.split('-')[1]; core = re.sub(r'\d+$', '', seg); a_raw, h_raw = gm_raw[gm]
    key = core[len(a_raw):] if core.startswith(a_raw) else (core[len(h_raw):] if core.startswith(h_raw) else core[3:])
    line = float(r0.thr); cts = float(r0.cts); per = {}
    for src in J.BOOKS:
        gq0 = idx.get((lg, r0.eid, r0.stat, src, round(line, 3)))
        if gq0 is None: continue
        gq0 = gq0[[key in pk for pk in gq0.pk]]
        gq = gq0[(gq0.t >= cts - 3600) & (gq0.t <= cts + 600)]
        if gq.empty: continue
        tmax = gq.t.max(); gl = gq[gq.t == tmax]; ov = gl[gl.sel == 'over']; un = gl[gl.sel == 'under']
        if ov.empty or un.empty: continue
        a = J.amer_to_p(ov.price.iloc[0]); b = J.amer_to_p(un.price.iloc[0])
        if not (0 < a < 1 and 0 < b < 1): continue
        # time since last move: earliest snapshot of the trailing run with the same over/under price
        hist = {}
        for t_, s_, p_ in zip(gq0.t, gq0.sel, gq0.price): hist.setdefault(t_, {})[s_] = p_
        ts_ = sorted(t_ for t_ in hist if t_ <= tmax and 'over' in hist[t_] and 'under' in hist[t_]); cur = (hist[tmax]['over'], hist[tmax]['under']); first = tmax; censored = True
        for t_ in reversed(ts_):
            if (hist[t_]['over'], hist[t_]['under']) == cur: first = t_
            else: censored = False; break
        per[src] = dict(p=J.pw(a, b), age_min=(cts - tmax) / 60.0, since_move_min=(cts - first) / 60.0, censored=censored)
    if not per: seen[tk] = None; continue
    seen[tk] = dict(nb=len(per), p=float(np.mean([v['p'] for v in per.values()])), since=float(min(v['since_move_min'] for v in per.values())), cens=bool(all(v['censored'] for v in per.values())))
OUT['tickers_total'] = len(seen); OUT['tickers_with_book'] = sum(v is not None for v in seen.values())
D['m'] = D.ticker.map(seen.get); M = D[D.m.notna()].copy()
M['nb'] = [m['nb'] for m in M.m]; M['pc_yes'] = [m['p'] for m in M.m]; M['since'] = [m['since'] for m in M.m]; M['cens'] = [m['cens'] for m in M.m]
M['pc'] = np.where(M.side == 'yes', M.pc_yes, 1 - M.pc_yes); M['gap'] = (M.pc - M.a) * 100; M = M.drop(columns=['m'])
K = pd.read_parquet('/workspace/master-betting/research/mass_search/data/k_legs.parquet')[['ticker', 'side', 'model_p', 'model_p_raw']]
M = M.merge(K, on=['ticker', 'side'], how='left'); M.to_pickle('/workspace/exp189_work/partA_matched.pkl')
OUT['matched_legs'] = int(len(M)); OUT['matched_games'] = int(M.gm.nunique()); OUT['matched_date_min'] = M.day.min(); OUT['matched_date_max'] = M.day.max(); OUT['matched_with_model_p'] = int(M.model_p.notna().sum()); OUT['matched_model_p_ge80'] = int((M.model_p >= .80).sum())
def boot(df, col):
    g = df.groupby('gm'); S = g[col].sum().values; N = g[col].size().values; rng = np.random.default_rng(SEED); n = len(S)
    if n < 2: return None
    o = np.empty(B)
    for i in range(B): k = rng.integers(n, size=n); o[i] = S[k].sum() / N[k].sum()
    return [round(float(np.percentile(o, 2.5)), 3), round(float(np.percentile(o, 97.5)), 3)]
def stats(df, mp=True):
    if len(df) == 0: return dict(n=0)
    df = df.assign(hm_ask=(df.y - df.a) * 100, hm_cons=(df.y - df.pc) * 100)
    s = dict(n=int(len(df)), n_games=int(df.gm.nunique()), n_days=int(df.day.nunique()), date_min=df.day.min(), date_max=df.day.max(), mean_ask=round(float(df.a.mean()), 4), mean_cons=round(float(df.pc.mean()), 4), hit=round(float(df.y.mean()), 4),
             hit_minus_ask_pp=round(float(df.hm_ask.mean()), 3), hit_minus_ask_CI95=boot(df, 'hm_ask'), hit_minus_cons_pp=round(float(df.hm_cons.mean()), 3), hit_minus_cons_CI95=boot(df, 'hm_cons'), flag='TOO SHORT (n_days<14)' if df.day.nunique() < 14 else 'ok')
    if mp and df.model_p.notna().all():
        df = df.assign(hm_mp=(df.y - df.model_p) * 100); s.update(mean_model_p=round(float(df.model_p.mean()), 4), hit_minus_model_p_pp=round(float(df.hm_mp.mean()), 3), hit_minus_model_p_CI95=boot(df, 'hm_mp'))
    return s
def buckets(df, mp=True):
    return {'>=+3': stats(df[df.gap >= 3], mp), '+1..+3': stats(df[(df.gap >= 1) & (df.gap < 3)], mp), 'rest(<+1)': stats(df[df.gap < 1], mp)}
W = {'primary': (M.day >= '2026-11-06') & (M.day <= '2026-11-27'), 'forward_Nov30_Dec3': M.day >= '2026-11-30', 'barred_Nov28_29': (M.day >= '2026-11-28') & (M.day <= '2026-11-29')}
OUT['windows'] = {k: dict(n_legs=int(v.sum()), n_days=int(M[v].day.nunique())) for k, v in W.items()}
PM = M[M.model_p >= 0.80]; PM = PM[PM.model_p_raw < 0.999]
OUT['primary_model_p'] = {k: buckets(PM[W[k][PM.index] if False else (PM.day >= '2026-11-06') & (PM.day <= '2026-11-27')] if k == 'primary' else PM[(PM.day >= '2026-11-28') & (PM.day <= '2026-11-29')] if k.startswith('barred') else PM[PM.day >= '2026-11-30']) for k in W}
b = OUT['primary_model_p']['primary']['>=+3']
OUT['PASS_IDEA245'] = dict(n=b.get('n', 0), n_ge_200=b.get('n', 0) >= 200, hit_minus_model_p=b.get('hit_minus_model_p_pp'), CI=b.get('hit_minus_model_p_CI95'),
                           verdict='UNTESTABLE (n<200)' if b.get('n', 0) < 200 else ('PASS' if (b.get('hit_minus_model_p_pp', 0) <= -3.0 and b['hit_minus_model_p_CI95'][1] < 0) else 'FAIL'))
PX = M[M.a >= 0.80]; sub = lambda df, k: df[(df.day >= '2026-11-06') & (df.day <= '2026-11-27')] if k == 'primary' else (df[(df.day >= '2026-11-28') & (df.day <= '2026-11-29')] if k.startswith('barred') else df[df.day >= '2026-11-30'])
OUT['proxy_ask_ge80'] = {k: buckets(sub(PX, k), mp=False) for k in W}
OUT['proxy_ask_ge80_NHL'] = {k: buckets(sub(PX[PX.lg == 'nhl'], k), mp=False) for k in W}; OUT['proxy_ask_ge80_NBA'] = {k: buckets(sub(PX[PX.lg == 'nba'], k), mp=False) for k in W}
OUT['V245a_NHL_primary_model_p'] = buckets(sub(PM[PM.lg == 'nhl'], 'primary'))
OUT['proxy_ask_ge80_by_fam_primary'] = {f'{lg}|{fam}': stats(g[g.gap >= 3], mp=False) for (lg, fam), g in sub(PX, 'primary').groupby(['lg', 'fam'])}
OUT['proxy_ask_ge80_gap_n'] = {k: int(len(sub(PX, k))) for k in W}
# control view (book-derived features): primary universe any n
CM = PM.copy(); CM['md'] = (CM.model_p - CM.pc) * 100; CM['res'] = (CM.y - CM.model_p) * 100
ctl = dict(n=int(len(CM)), n_ge3=int((CM.gap >= 3).sum()))
for lab, df in (('model_eq_consensus(|d|<1pp)', CM[CM.md.abs() < 1]), ('model_differs(|d|>=1pp)', CM[CM.md.abs() >= 1])): ctl[lab] = buckets(df)
if len(CM) >= 60:
    X = np.column_stack([np.ones(len(CM)), CM.gap, CM.md]); rng = np.random.default_rng(SEED); gms = CM.gm.values; ug = np.unique(gms); byg = {g: np.where(gms == g)[0] for g in ug}; cf = []
    for _ in range(B):
        ii = np.concatenate([byg[g] for g in rng.choice(ug, len(ug))]); cf.append(np.linalg.lstsq(X[ii], CM.res.values[ii], rcond=None)[0])
    co = np.linalg.lstsq(X, CM.res.values, rcond=None)[0]; cf = np.array(cf)
    ctl['ols_res_on_gap_and_model_minus_cons'] = dict(coef_gap=round(float(co[1]), 4), CI95_gap=[round(float(np.percentile(cf[:, 1], 2.5)), 4), round(float(np.percentile(cf[:, 1], 97.5)), 4)], coef_model_minus_cons=round(float(co[2]), 4), CI95_mc=[round(float(np.percentile(cf[:, 2], 2.5)), 4), round(float(np.percentile(cf[:, 2], 97.5)), 4)])
else: ctl['ols'] = 'too thin (n<60)'
OUT['control_book_derived'] = ctl
# V-245b minutes since last book move
SB = {'<=60': (-1, 60), '60-180': (60, 180), '>180_or_never': (180, 1e9)}
def vb(df, label):
    o = {}
    for k, (lo, hi) in SB.items():
        x = df[(df.since > lo) & (df.since <= hi)]; xg = x[x.gap >= 3]
        o[k] = dict(n_all=int(len(x)), ge3=stats(xg, mp=False) if len(xg) >= 30 else dict(n=int(len(xg)), note='untestable (<30)'), rest=stats(x[x.gap < 3], mp=False) if len(x) else dict(n=0))
    return o
OUT['V245b_proxy_ask_ge80_primary'] = vb(sub(PX, 'primary'), 'proxy'); OUT['V245b_all_matched_primary'] = vb(sub(M, 'primary'), 'all')
OUT['V245b_since_move_pctiles'] = {k: round(float(v), 1) for k, v in sub(M, 'primary').since.describe(percentiles=[.1, .5, .9]).items()}; OUT['V245b_censored_share'] = round(float(sub(M, 'primary').cens.mean()), 3)
OUT['all_matched_buckets_primary'] = buckets(sub(M, 'primary'), mp=False)
OUT['runtime_s'] = round(time.time() - t0)
json.dump(OUT, open(f'{SD}/exp189_partA_veto_results.json', 'w'), indent=1, default=str)
print('A done', OUT['runtime_s'], 's', 'matched', OUT['matched_legs'], 'model_p>=.80', OUT['matched_model_p_ge80'], OUT['PASS_IDEA245'])
