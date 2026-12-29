"""POST-HOC (not in PREREG) descriptive splits of LIVE_shipped on the points alt legs, to explain WHY the pooled >=.80 gap is ~0 while >=.90 is overconfident. Labelled exploratory; no decisions rest on it."""
import json, numpy as np, pandas as pd
df = pd.read_pickle('/tmp/floor_rescore_points_legs.pkl'); B = 2000; rng = np.random.default_rng(20261203)
def cell(d, col, label):
    if len(d) == 0: return dict(label=label, n=0)
    p = d[col].values; y = d.y.values.astype(float); ids = {}; idx = np.array([ids.setdefault(x, len(ids)) for x in d.gid.values]); nC = len(ids)
    cn = np.bincount(idx, minlength=nC).astype(float); cg = np.bincount(idx, weights=p - y, minlength=nC); v = np.empty(B)
    for b in range(B): w = np.bincount(rng.integers(nC, size=nC), minlength=nC); v[b] = (w * cg).sum() / (w * cn).sum() * 100
    return dict(label=label, n=int(len(d)), n_games=nC, hit=round(float(y.mean()), 4), mean_p=round(float(p.mean()), 4), gap_pp=round(float((p.mean() - y.mean()) * 100), 2), gap_game_CI95=[round(float(np.percentile(v, 2.5)), 2), round(float(np.percentile(v, 97.5)), 2)])
out = {}
d = df[df.has_mu].copy(); d['floor_rung'] = d.k.isin([10, 15, 20])
for col in ('LIVE_shipped', 'FC_shipped', 'BK_shipped'):
    for thr in (.80, .90):
        for nm, m in (('rung k in {10,15,20}', d.floor_rung), ('other k (coef r=2 path)', ~d.floor_rung)):
            out[f'{col} own>={thr} {nm}'] = cell(d[(d[col] >= thr) & m], col, f'{col} own>={thr} {nm}')
for thr in (.80, .90):
    for lo, hi in ((0, 10), (10, 15), (15, 20), (20, 99)):
        m = (d.k >= lo) & (d.k < hi); out[f'LIVE_shipped own>={thr} k in [{lo},{hi})'] = cell(d[(d.LIVE_shipped >= thr) & m], 'LIVE_shipped', f'LIVE_shipped own>={thr} k[{lo},{hi})')
# does a flat 2pp cut at >=.90 fix the top bin? (descriptive, in-sample on holdout, NOT a fitted candidate)
d['LIVE_hi_cut'] = np.where(d.LIVE_shipped >= .90, d.LIVE_shipped - .02, d.LIVE_shipped)
RUNGS = [5, 10, 15, 20, 25, 30, 35, 40]  # Kalshi KXNBAPTS rungs seen in data/real_kalshi_combos.jsonl leg tickers
d['ladder'] = d.k.isin(RUNGS); out['share_of_S182_legs_on_ladder_rungs'] = dict(n_S182=int((d.KA_raw >= .8).sum()), n_on_rung=int(((d.KA_raw >= .8) & d.ladder).sum()))
for col in ('KA_raw', 'KA_cut', 'LIVE_shipped', 'LIVE_clean', 'FC_shipped', 'BK_shipped'):
    for thr in (.80, .90):
        for nm, m in (('ladder rungs', d.ladder), ('off-ladder', ~d.ladder)): out[f'{col} own>={thr} {nm}'] = cell(d[(d[col] >= thr) & m], col, f'{col} own>={thr} {nm}')
out['note'] = 'exploratory; selection of splits after seeing results; use only to design a forward test'
json.dump(out, open('results_posthoc_ksplit.json', 'w'), indent=1)
for k, v in out.items():
    if isinstance(v, dict) and 'n' in v: print(k, v['n'], v.get('hit'), v.get('mean_p'), v.get('gap_pp'), v.get('gap_game_CI95'))
