#!/usr/bin/env python3
"""AFL-1 aggregation: combine shard outputs, compute game-clustered t-stats, write report + summary JSON.
Reads only AFL-1 shard outputs and the AFL-1 input metadata. Low memory: one shard at a time."""
import json, glob, os, math
import numpy as np, pandas as pd

RUNS = '/workspace/master-betting/research/agent37_fleet/runs'
B = os.path.join(RUNS, 'afl1_first_batch')
FEE = 0.07
FLOORS = [0.70, 0.75, 0.80, 0.85, 0.90]
TAUS = [0.02, 0.04, 0.06]

def fee(a):
    return FEE * a * (1 - a)

def clustered_t(v, clusters):
    """t-stat of mean(v) with CR0 cluster-robust SE (clusters = games)."""
    v = np.asarray(v, float)
    if len(v) < 2:
        return None, 0
    m = v.mean()
    df = pd.DataFrame({'r': v - m, 'c': np.asarray(clusters).astype(str)})
    s = df.groupby('c')['r'].sum().to_numpy()
    G = len(s)
    if G < 2:
        return None, G
    var = (s ** 2).sum() * (G / (G - 1)) / (len(v) ** 2)
    if var <= 0:
        return None, G
    return float(m / math.sqrt(var)), G

summary = json.load(open(os.path.join(B, 'summary.json')))
jobs = summary['jobs']
meta = json.load(open('/workspace/master-betting/research/agent37_fleet/jobs/afl1_inputs/inputs_meta.json'))

metrics, strategies, folds, fwd, shard_index = [], [], [], [], {}
for d in sorted(glob.glob(os.path.join(B, '0*'))):
    o = os.path.join(d, 'output')
    res = json.load(open(os.path.join(o, 'result.json')))
    name = os.path.basename(d)
    shard_index[(res['family'], res.get('sport'), res.get('model'))] = name
    tag = {'shard': name, 'family': res['family'], 'job_sport': res.get('sport'), 'job_model': res.get('model')}
    for fn, acc in [('metrics.csv', metrics), ('strategies.csv', strategies), ('folds.csv', folds), ('forward_secondary.csv', fwd)]:
        p = os.path.join(o, fn)
        if os.path.exists(p) and os.path.getsize(p) > 0:
            try:
                x = pd.read_csv(p)
            except pd.errors.EmptyDataError:
                continue
            for k, v in tag.items():
                x[k] = v
            acc.append(x)
M = pd.concat(metrics, ignore_index=True)
S = pd.concat(strategies, ignore_index=True)
FO = pd.concat(folds, ignore_index=True).drop_duplicates(['sport', 'test_season'])
FW = pd.concat(fwd, ignore_index=True) if fwd else pd.DataFrame()

# ---------- clustered t-stats from saved OOS predictions ----------
trows = []
def eval_rules(df, pcol, label, sport, season, family):
    p = df[pcol].to_numpy(float); a = df['ask'].to_numpy(float); y = df['hit'].to_numpy(float)
    g = df['gid'].astype(str).to_numpy(); side = df['side'].to_numpy()
    valid = np.isfinite(p) & np.isfinite(a) & np.isfinite(y)
    cost = a + fee(a); pnl = y - cost
    rules = [('floor_%.2f' % f, valid & (p >= f)) for f in FLOORS]
    rules += [('floor_%.2f_%s' % (f, s), valid & (p >= f) & (side == s)) for f in (0.75, 0.85) for s in ('YES', 'NO')]
    ev = p - a - fee(a)
    rules += [('edge_ev_gt_%.2f' % t, valid & (ev > t)) for t in TAUS]
    rules += [('all_legs', valid)]
    out = []
    for rn, m in rules:
        n = int(m.sum())
        if n < 20:
            continue
        t, G = clustered_t(pnl[m], g[m])
        out.append({'family': family, 'sport': sport, 'test_season': season, 'predictor': label, 'rule': rn, 'n': n,
                    'n_games': G, 'hit': float(y[m].mean()), 'mean_p': float(p[m].mean()), 'mean_ask': float(a[m].mean()),
                    'roi_net_pct': float(pnl[m].sum() / cost[m].sum() * 100), 't_cluster_pnl': t})
    return out

for (fam, sport, model), name in shard_index.items():
    o = os.path.join(B, name, 'output')
    if fam == 'fs':
        pr = pd.read_parquet(os.path.join(o, 'preds.parquet'))
        for season, te in pr.groupby('season'):
            for pc in [c for c in pr.columns if c.startswith('p_')]:
                trows += eval_rules(te, pc, pc[2:], sport, season, 'fs')
        del pr
    elif fam == 'scored':
        legs = pd.read_parquet('/workspace/master-betting/research/agent37_fleet/jobs/afl1_inputs/fs_legs.parquet',
                               columns=['leg_id', 'sport', 'season', 'gid', 'side', 'ask', 'fair', 'hit'])
        sc = pd.read_parquet('/workspace/master-betting/research/agent37_fleet/jobs/afl1_inputs/fs_scored.parquet')
        legs = legs[legs.sport == sport]
        sc = sc[sc.sport == sport].drop(columns=['sport', 'season'])
        m = legs.merge(sc, on='leg_id', how='left', validate='1:1')
        sched = {'NFL': ['2024-25', '2025-26'], 'NHL': ['2024-25', '2025-26'], 'NCAAB': ['2025-26']}[sport]
        for season in sched:
            te = m[m.season == season]
            for pc in ['fair'] + [c for c in sc.columns if c.startswith('p_')]:
                if te[pc].notna().mean() < 0.99:
                    continue
                trows += eval_rules(te, pc, pc, sport, season, 'scored')
        del legs, sc, m
T = pd.DataFrame(trows)

# Brier-difference clustered t vs market fair
brows = []
for (fam, sport, model), name in shard_index.items():
    o = os.path.join(B, name, 'output')
    if fam == 'fs':
        pr = pd.read_parquet(os.path.join(o, 'preds.parquet'))
        for season, te in pr.groupby('season'):
            y = te['hit'].to_numpy(float); ref = te['fair'].to_numpy(float)
            for pc in [c for c in pr.columns if c.startswith('p_')]:
                d = (te[pc].to_numpy(float) - y) ** 2 - (ref - y) ** 2
                t, G = clustered_t(d, te['gid'])
                brows.append({'family': 'fs', 'sport': sport, 'test_season': season, 'predictor': pc[2:], 'n': int(len(te)),
                              'n_games': G, 'brier': float(np.mean((te[pc].to_numpy(float) - y) ** 2)), 'brier_fair': float(np.mean((ref - y) ** 2)),
                              'brier_diff_vs_fair': float(np.mean(d)), 't_cluster_brier_diff': t})
        del pr
BR = pd.DataFrame(brows)
sc_m = M[M.family == 'scored'].copy()

outdir = RUNS
T.to_csv(os.path.join(B, 'afl1_strategy_tstats.csv'), index=False)
BR.to_csv(os.path.join(B, 'afl1_brier_tstats.csv'), index=False)
M.to_csv(os.path.join(B, 'afl1_all_metrics.csv'), index=False)
S.to_csv(os.path.join(B, 'afl1_all_strategies.csv'), index=False)

# candidates: positive net ROI, n>=100
cand = T[(T.n >= 100)].copy()
cand['clears_t3'] = cand.t_cluster_pnl >= 3.0
pos = cand[(cand.roi_net_pct > 0)]
print('strategy rows', len(T), 'positive ROI n>=100:', len(pos), 'of which t>=3:', int((pos.t_cluster_pnl >= 3).sum()))
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 400); pd.set_option('display.max_columns', 30)
print(pos.sort_values(['sport', 'predictor', 'test_season', 'rule']).round(4).to_string())
print(BR.round(5).to_string())
