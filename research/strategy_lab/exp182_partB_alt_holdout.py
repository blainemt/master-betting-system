"""Exp 182 Part B: scout-182 alt-line dispersion test with REAL main lines. Spec exp182_SPEC_exploratory.md (hashed first). Read-only (kalshi_alt imported, odds_hist.db opened mode=ro)."""
import os, sys, json, math, time, sqlite3, statistics, collections
import numpy as np
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; sys.path.insert(0, R); os.chdir(R)
from pathlib import Path
from models.lab import kalshi_alt as KA
from odds_hist.eval import contracts, devig, outcomes
BB = 4000; rng = np.random.default_rng(182); T0 = time.time()
out = dict(spec_sha256=open(f'{SD}/exp182_SHA256_spec.txt').read().split()[0], seed=182, B=BB)
import pandas as pd
CP = pd.read_pickle(f'{R}/data/nba_factors/contracts.pkl'); CP = CP[CP.market.isin(['player_points', 'player_rebounds', 'player_assists', 'player_threes'])]
print('contracts.pkl rows', len(CP), round(time.time() - T0), 's', flush=True)
def season(d): return int(d[:4]) - (int(d[5:7]) < 7)
M = []
for r in CP.itertuples():
    p = float(r.market_p)
    if not (0 < p < 1) or r.actual != r.actual: continue
    M.append(dict(actual=float(r.actual), line=float(r.line), p=p, date=str(r.date)[:10], gid=str(r.gid), pid=str(r.pid), market=r.market, season=season(str(r.date)[:10])))
out['n_main_rows'] = len(M); out['main_rows_by_season'] = dict(collections.Counter(m['season'] for m in M)); out['date_max_main'] = max(m['date'] for m in M)
# ---- fit dispersion on dates <= 2025-06-30 (same grouping as fit_artifact)
def fit_on(sel):
    g = collections.defaultdict(list)
    for m in sel: g['nba|PROP:' + m['market'] + '|' + KA.bucket(m['line'])].append(m)
    P = {}
    for k, rs in g.items():
        rs.sort(key=lambda r: (r['date'], r['gid'], r['pid']))
        if len(rs) >= 2: P[k] = KA.fit_dispersion([r['actual'] for r in rs], [r['line'] for r in rs], [r['p'] for r in rs])
    return P
FIT = [m for m in M if m['date'] <= '2025-06-30']; P_all = fit_on(FIT); art = KA.artifact()['parameters']
out['dispersion_fit_2023_25'] = {k: round(v, 3) for k, v in P_all.items() if k.startswith('nba|PROP:player_points')}
out['dispersion_vs_shipped_artifact'] = {k: [round(v, 3), round(art[k]['dispersion'], 3)] for k, v in P_all.items() if k in art and k.startswith('nba|PROP:player_points')}
print('fit done', round(time.time() - T0), 's', flush=True)
# ---- prior CV from outcomes
PF = pd.read_pickle(f'{R}/data/nba_factors/player_features.pkl')[['pid', 'gid', 'date', 'season', 'dnp', 'pts']]; PF = PF[(PF.dnp == 0) & PF.pts.notna()].sort_values(['pid', 'date']); cv = {}
for (pid, ssn), g in PF.groupby(['pid', 'season']):
    pts = g.pts.values.astype(float); gids = g.gid.values
    if len(pts) <= 8: continue
    cs = np.cumsum(pts); cs2 = np.cumsum(pts ** 2)
    for i in range(8, len(pts)):
        n = i; mu = cs[i - 1] / n; var = max(0.0, (cs2[i - 1] - n * mu * mu) / (n - 1)); cv[(str(pid), str(gids[i]))] = math.sqrt(var) / mu if mu > 0 else None
def cvof(m): return cv.get((m['pid'], m['gid']))
ptsfit = [m for m in FIT if m['market'] == 'player_points' and m['line'] % 1 == .5 and cvof(m) is not None]
CUT = float(np.percentile([cvof(m) for m in ptsfit], 200 / 3)); out['cv_high_cut_top_tercile'] = round(CUT, 4); out['n_fit_rows_with_cv'] = len(ptsfit)
DS = (2, 3, 4, 5, 6, 7, 8)
def alts(sel, P, market='player_points'):
    A = []
    for m in sel:
        if m['market'] != market or m['line'] % 1 != .5: continue
        k = 'nba|PROP:' + m['market'] + '|' + KA.bucket(m['line'])
        if k not in P: continue
        c = cvof(m)
        for d in DS:
            al = m['line'] - d
            if al < .5: continue
            try: pm = KA.fair_probability('nba', 'PROP:' + market, al, m['line'], m['p'], P[k])[0]
            except Exception: continue
            A.append(dict(p=pm, y=int(m['actual'] > al), d=d, gid=m['gid'], pid=m['pid'], date=m['date'], cv=c, hi=(c is not None and c > CUT), main=m['line'], pmain=m['p']))
    return A
def clus_ci(A, key, fn, B=BB):
    ids = {}; 
    for a in A: ids.setdefault(a[key], len(ids))
    nC = len(ids); idx = np.array([ids[a[key]] for a in A]); p = np.array([a['p'] for a in A]); y = np.array([a['y'] for a in A])
    cn = np.bincount(idx, minlength=nC).astype(float); cp = np.bincount(idx, weights=p, minlength=nC); cy = np.bincount(idx, weights=y, minlength=nC); pt = (cn.sum(), cp.sum(), cy.sum()); vals = []
    for _ in range(B):
        w = np.bincount(rng.integers(nC, size=nC), minlength=nC); n_, p_, y_ = (w * cn).sum(), (w * cp).sum(), (w * cy).sum(); vals.append(fn(n_, p_, y_))
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)), nC
gapf = lambda n, p, y: (p - y) / n * 100
def stat(A, label):
    if not A: return dict(label=label, n=0)
    n = len(A); mp = float(np.mean([a['p'] for a in A])); hit = float(np.mean([a['y'] for a in A])); g_lo, g_hi, ng = clus_ci(A, 'gid', gapf); p_lo, p_hi, npl = clus_ci(A, 'pid', gapf)
    dates = sorted({a['date'] for a in A}); return dict(label=label, n=n, n_games=ng, n_players=npl, date_min=dates[0], date_max=dates[-1], n_days=len(dates), hit=round(hit, 4), mean_p=round(mp, 4), gap_pp=round((mp - hit) * 100, 2), gap_game_CI95=[round(g_lo, 2), round(g_hi, 2)], gap_player_CI95=[round(p_lo, 2), round(p_hi, 2)])
HOLD = [m for m in M if m['date'] >= '2025-07-01']; V2 = [m for m in M if '2024-07-01' <= m['date'] <= '2025-06-30']
A_h = alts(HOLD, P_all); print('holdout alts', len(A_h), round(time.time() - T0), 's', flush=True)
HI = [a for a in A_h if a['p'] >= .80]
res = {}
res['primary_holdout_2025_26_points_p_ge_.80'] = stat(HI, 'PRIMARY holdout 2025-26, points, alts d=2..8, p_model>=.80')
res['all_alts_holdout_any_p'] = stat(A_h, 'all alts any p')
res['by_d'] = {d: stat([a for a in HI if a['d'] == d], f'd={d}') for d in DS}
res['by_band'] = {'.80-.90': stat([a for a in HI if a['p'] < .90], '.80-.90'), '>=.90': stat([a for a in HI if a['p'] >= .90], '>=.90')}
res['by_cv'] = {'high_cv': stat([a for a in HI if a['hi']], 'high CV (top tercile)'), 'other_known_cv': stat([a for a in HI if a['cv'] is not None and not a['hi']], 'low/mid CV'), 'cv_unknown': stat([a for a in HI if a['cv'] is None], 'cv unknown')}
res['by_month'] = {mth: stat([a for a in HI if a['date'][:7] == mth], mth) for mth in sorted({a['date'][:7] for a in HI})}
res['by_main_line_bucket'] = {b: stat([a for a in HI if KA.bucket(a['main']) == b], b) for b in sorted({KA.bucket(a['main']) for a in HI})}
# second view: 2024-25 scored with fit on 2023-24 only
P_2324 = fit_on([m for m in M if m['date'] <= '2024-06-30']); A_v2 = alts(V2, P_2324); res['second_view_2024_25_fit_2023_24'] = stat([a for a in A_v2 if a['p'] >= .80], 'view2: 2024-25 scored, fit 2023-24, p>=.80')
res['second_view_by_cv_high'] = stat([a for a in A_v2 if a['p'] >= .80 and a['hi']], 'view2 high CV')
n_p = res['primary_holdout_2025_26_points_p_ge_.80']
verdict = 'TOO THIN' if n_p['n'] < 2000 else ('KILL (gap <= 0.7pp)' if n_p['gap_pp'] <= .7 else ('HOLDS (gap>0.7pp, game CI lower>0)' if n_p['gap_game_CI95'][0] > 0 else 'INCONCLUSIVE'))
res['verdict'] = verdict; out.update(res)
print(json.dumps(res, indent=1, default=str)[:6000], flush=True)
# ---- if HOLDS: dud mixture vs flat cut
if verdict.startswith('HOLDS'):
    from scipy.optimize import minimize_scalar
    A_f = [a for a in alts([m for m in FIT if m['season'] in (2023, 2024)], P_all) if a['p'] >= .80]
    def ll(A, f): 
        p = np.clip(np.array([f(a) for a in A]), 1e-6, 1 - 1e-6); y = np.array([a['y'] for a in A]); return -float(np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    dl = {}
    for cls, sel in (('high', lambda a: a['hi']), ('other', lambda a: not a['hi'])):
        S = [a for a in A_f if sel(a)]; dl[cls] = float(minimize_scalar(lambda d: ll(S, lambda a: (1 - d) * a['p']), bounds=(0, .3), method='bounded').x) if S else 0.0
    out['dud_delta_fit_seasons'] = dl
    fns = {'raw': lambda a: a['p'], 'flat_cut_2_3pp': lambda a: a['p'] - (.03 if a['hi'] else .02), 'dud_mixture': lambda a: (1 - (dl['high'] if a['hi'] else dl['other'])) * a['p']}
    cmp_ = {}
    for nm, f in fns.items():
        pp = np.clip(np.array([f(a) for a in HI]), 1e-6, 1 - 1e-6); y = np.array([a['y'] for a in HI]); cmp_[nm] = dict(logloss=round(-float(np.mean(y * np.log(pp) + (1 - y) * np.log(1 - pp))), 5), brier=round(float(np.mean((pp - y) ** 2)), 5), mean_p=round(float(pp.mean()), 4), gap_pp=round((pp.mean() - y.mean()) * 100, 2), gap_high_cv_pp=round(float((pp[[a['hi'] for a in HI]].mean() - y[[a['hi'] for a in HI]].mean()) * 100), 2))
    def dll(f1, f2):
        gids = {}; 
        for a in HI: gids.setdefault(a['gid'], len(gids))
        idx = np.array([gids[a['gid']] for a in HI]); y = np.array([a['y'] for a in HI]); L = []
        for f in (f1, f2): pp = np.clip(np.array([f(a) for a in HI]), 1e-6, 1 - 1e-6); L.append(-(y * np.log(pp) + (1 - y) * np.log(1 - pp)))
        d = L[1] - L[0]; cs = np.bincount(idx, weights=d); cn = np.bincount(idx).astype(float); bs = []
        for _ in range(BB): w = np.bincount(rng.integers(len(cs), size=len(cs)), minlength=len(cs)); bs.append((w * cs).sum() / (w * cn).sum())
        return dict(mean_diff=round(float(d.mean()), 5), CI95=[round(float(np.percentile(bs, 2.5)), 5), round(float(np.percentile(bs, 97.5)), 5)])
    out['cut_compare_holdout'] = cmp_; out['logloss_diff_flat_minus_raw'] = dll(fns['raw'], fns['flat_cut_2_3pp']); out['logloss_diff_dud_minus_raw'] = dll(fns['raw'], fns['dud_mixture']); out['logloss_diff_dud_minus_flat'] = dll(fns['flat_cut_2_3pp'], fns['dud_mixture'])
    print(json.dumps({k: out[k] for k in ('dud_delta_fit_seasons', 'cut_compare_holdout', 'logloss_diff_flat_minus_raw', 'logloss_diff_dud_minus_raw', 'logloss_diff_dud_minus_flat')}, indent=1), flush=True)
# ---- other markets (descriptive, holdout, p>=.80)
oth = {}
for mk in ('player_rebounds', 'player_assists', 'player_threes'):
    A = [a for a in alts(HOLD, P_all, mk) if a['p'] >= .80]; oth[mk] = stat(A, mk) if A else dict(n=0)
out['other_markets_descriptive'] = oth; print(json.dumps(oth, indent=1), flush=True)
# ---- does floor_cal absorb it? (read-only artifact + our own graded legs)
fc = json.load(open(f'{R}/data/iteration/floor_cal_v1.json'))['markets']['nba:points']
out['floor_cal_nba_points'] = dict(r=fc['r'], chosen_shape=fc['chosen_shape'], posthoc_live={k: v['posthoc_live'] for k, v in fc['posthoc'].items()}, eligibility={k: {a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items()} for k, v in fc['eligibility'].items()}, rule='eligible if n>=200 and hit >= mean_model - .02 on pooled >=.90 contracts; no Platt applied to points floors (posthoc_live False)')
src = open(f'{SD}/exp177_mc_cap_v122a_v227a.py').read(); ns = {'__name__': 'e177prefix'}; exec(compile(src[:src.index('# ---------------- assignments')], 'e177prefix', 'exec'), ns)
ASK, CAP, cals, TM = (ns[k] for k in ('ASK', 'CAP', 'cals', 'TM')); LR = json.load(open(f'{SD}/exp180_leg_results.json'))['legs']; rowsr = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
gc = {r['corrects_ref_id'] for r in rowsr if r.get('graded_complete') in (True, 'True')}
legs = {}
for x in TM:
    for t, sd in x['legs']:
        if t.startswith('KXNBAPTS') and (t, sd) not in legs and t in LR and t in ASK and t in cals: legs[(t, sd)] = dict(hit=int(LR[t]['result'] == sd), ask=ASK[t], cu=float(np.mean(cals[t])), cap=CAP[t], game=t.split('-')[1], night=x['night'])
L = [v for v in legs.values() if v['cu'] >= .80]
def gstat(L, key):
    if not L: return dict(n=0)
    g = collections.defaultdict(list)
    for v in L: g[v['game'] + v['night']].append(v)
    keys = list(g); arr = np.array([[len(g[k]), sum(v['hit'] for v in g[k]), sum(v[key] for v in g[k])] for k in keys]); bs = []
    for _ in range(BB): w = rng.integers(len(keys), size=len(keys)); s = arr[w].sum(0); bs.append((s[2] - s[1]) / s[0] * 100)
    n = len(L); return dict(n=n, n_games=len(keys), nights=len({v['night'] for v in L}), hit=round(sum(v['hit'] for v in L) / n, 4), mean=round(float(np.mean([v[key] for v in L])), 4), gap_pp=round((np.mean([v[key] for v in L]) - sum(v['hit'] for v in L) / n) * 100, 2), game_CI95_pp=[round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)], label='TOO SHORT (3 nights)')
out['own_graded_nba_points_legs_dec1_3_cal_use_ge_.80'] = dict(note='unique legs, graded_complete tickets (V-232a) only via exp180 finalized results; a leg is counted once', n_graded_complete_tickets=len(gc), vs_cal_cap=gstat(L, 'cap'), vs_ask=gstat(L, 'ask'), vs_cal_use=gstat(L, 'cu'))
print(json.dumps(out['own_graded_nba_points_legs_dec1_3_cal_use_ge_.80'], indent=1), flush=True)
json.dump(out, open(f'{SD}/exp182_partB_alt_holdout_results.json', 'w'), indent=1, default=str); print('DONE', round(time.time() - T0), 's')
