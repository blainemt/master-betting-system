"""Exp 210 IDEA-270 (Ideas run 96): which p admits floor legs? PAPER, read-only.
Preregistered pass (from IDEA-270 text, fixed before outcomes): legs admitted ONLY by p_adj (p_adj >= floor, cal_use < floor)
hit minus ask <= -3pp, game-clustered 90% CI upper < 0, n >= 100 unique legs -> drop the OR rule. Else not supported / too small.
Also: hit minus p for cal_use, p_adj, min(both) on all graded floor legs. V-270a: same by sport.
Data: exp197_lib.load() (graded_complete regrade join), floor-tier tickets (model_floor not null), UNIQUE (ticker, side) first occurrence.
Game-clustered bootstrap B=2000 seed 20261208."""
import json, os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exp197_lib as L
df, audit, unm, nrg = L.load()
df = df[df.model_floor.notna()].copy()
P = {}
for fn in df.receipt.unique():
    d = json.load(open(os.path.join(L.ROOT, 'data', 'real_bets', fn)))
    for l in d['legs']:
        P[(fn, l.get('ticker'), str(l.get('side')).lower())] = (L.fnum(l.get('p_adj')), L.fnum(l.get('cal_use')), L.fnum(l.get('model_p')), l.get('sport'))
df['p_adj'] = [P.get((r.receipt, r.ticker, r.side), (None,)*4)[0] for r in df.itertuples()]
df['cal_use'] = [P.get((r.receipt, r.ticker, r.side), (None,)*4)[1] for r in df.itertuples()]
df['sport'] = [P.get((r.receipt, r.ticker, r.side), (None,)*4)[3] for r in df.itertuples()]
df = df.drop_duplicates(['ticker', 'side']).copy()
df['pmin'] = df[['p_adj', 'cal_use']].min(axis=1)
rng = np.random.default_rng(20261208)
def boot(sub, col):
    sub = sub.dropna(subset=[col, 'y'])
    if len(sub) < 2: return dict(n=len(sub))
    g = sub.groupby('game'); keys = list(g.groups); A = {k: (s.y.values - s[col].values) for k, s in g}
    est = float(np.mean(np.concatenate([A[k] for k in keys])))
    bs = []
    for _ in range(2000):
        ks = rng.choice(len(keys), len(keys)); v = np.concatenate([A[keys[i]] for i in ks]); bs.append(v.mean())
    lo, hi = np.percentile(bs, [5, 95])
    return dict(n=int(len(sub)), games=int(len(keys)), hit=round(float(sub.y.mean()), 4), p=round(float(sub[col].mean()), 4), diff_pp=round(100*est, 2), ci90=[round(100*lo, 2), round(100*hi, 2)], days=sorted(sub.legdate.dropna().unique().tolist()))
out = dict(n_legs=len(df), n_with_padj=int(df.p_adj.notna().sum()), n_with_cal_use=int(df.cal_use.notna().sum()), audit=audit)
f = df.model_floor
df['grp'] = np.select([(df.p_adj >= f) & (df.cal_use < f), (df.p_adj >= f) & (df.cal_use >= f), (df.p_adj < f) & (df.cal_use >= f)], ['padj_only', 'both', 'cal_only'], 'neither_or_na')
out['group_counts'] = df.grp.value_counts().to_dict()
for c in ['cal_use', 'p_adj', 'pmin', 'ask']: out[f'all_hit_minus_{c}'] = boot(df, c)
for gname in ['padj_only', 'both', 'cal_only']:
    s = df[df.grp == gname]; out[f'{gname}_hit_minus_ask'] = boot(s, 'ask'); out[f'{gname}_hit_minus_cal_use'] = boot(s, 'cal_use')
for sp in sorted(df.sport.dropna().unique()):
    s = df[df.sport == sp]; out[f'V270a_{sp}'] = dict(all_minus_ask=boot(s, 'ask'), padj_only_minus_ask=boot(s[s.grp == 'padj_only'], 'ask'), n_padj_only=int((s.grp == 'padj_only').sum()))
po = out['padj_only_hit_minus_ask']
out['verdict'] = ('PASS drop OR rule' if po.get('n', 0) >= 100 and po.get('diff_pp', 0) <= -3 and po['ci90'][1] < 0 else ('TOO SMALL (n<100)' if po.get('n', 0) < 100 else 'NOT SUPPORTED'))
json.dump(out, open(os.path.join(L.HERE, 'exp210_idea270_results.json'), 'w'), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
