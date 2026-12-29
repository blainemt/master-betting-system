"""IDEA-251 step 1: build TRAIN (<=2025-06-30) and TEST (>=2025-07-01) alt legs with FC/BK components (shipped + clean constants). PREREG.md committed first. Read-only."""
import os, sys, json, math, time
import numpy as np, pandas as pd
R = '/workspace/master-betting'; OUT = f'{R}/research/model_continuous/bk_fc_disagreement_2026-12-04'
sys.path.insert(0, R); os.chdir(R); T0 = time.time()
src = open(f'{R}/research/model_continuous/floor_path_rescore_2026-12-04/score.py').read()
cut = src.index('HOLD = [m for m in M if m')
ns = {'__name__': 'mr_prefix'}; exec(compile(src[:cut], 'mr_prefix', 'exec'), ns)
M, DS, feat, live_pieces, SHIP, CLEAN, STAT, MK = (ns[k] for k in ('M', 'DS', 'feat', 'live_pieces', 'SHIP', 'CLEAN', 'STAT', 'MK'))
print('prefix done', round(time.time() - T0), flush=True)
CP = pd.read_pickle(f'{R}/data/nba_factors/contracts.pkl'); CP = CP[CP.market.isin(list(MK))]
BOOKS = {(str(r.gid), str(r.pid), r.market, float(r.line)): int(r.books) for r in CP.itertuples() if r.books == r.books}
parts = []
for market, (st, mk) in MK.items():
    rows = []
    for m in M:
        if m['market'] != market or m['line'] % 1 != .5: continue
        nb = BOOKS.get((m['gid'], m['pid'], market, m['line']), -1)
        for d in DS:
            al = m['line'] - d
            if al < .5: continue
            rows.append((int(m['actual'] > al), d, m['gid'], m['pid'], m['date'], m['line'], m['p'], al, int(al + .5), nb))
    df = pd.DataFrame(rows, columns=['y', 'd_off', 'gid', 'pid', 'date', 'main', 'pmain', 'al', 'k', 'books']); df['mkt'] = st
    f = [feat(p, d) for p, d in zip(df.pid, df.date)]; ok = np.array([x is not None for x in f]); mu = np.array([x[mk] if x else np.nan for x in f]); df['mu'] = mu; df['has_mu'] = ok
    for nm, C in (('shipped', SHIP), ('clean', CLEAN)):
        pf = np.full(len(df), np.nan); pb = pf.copy(); pl = pf.copy()
        a, b_, c_ = live_pieces(C, st, df.k.values[ok], mu[ok], df.main.values[ok], df.pmain.values[ok]); pf[ok] = a; pb[ok] = b_; pl[ok] = c_
        df['FC_' + nm] = pf; df['BK_' + nm] = pb; df['LIVE_' + nm] = pl
    parts.append(df); print(st, len(df), 'mu', int(ok.sum()), round(time.time() - T0), flush=True)
D = pd.concat(parts, ignore_index=True); D['split'] = np.where(D.date <= '2025-06-30', 'train', 'test')
D.to_pickle('/tmp/bkfc_legs.pkl')
info = dict(rows=int(len(D)), by=D.groupby(['split', 'mkt']).agg(n=('y', 'size'), n_mu=('has_mu', 'sum'), games=('gid', 'nunique'), dmin=('date', 'min'), dmax=('date', 'max')).reset_index().to_dict('records'),
            clean_consts=dict(floor_r=ns['clean_fc'], coef_r=ns['clean_coef'], book_size={k: float(v) for k, v in ns['clean_size'].items()}), books_missing=int((D.books < 0).sum()))
# reproduction check vs replica pickle (components only; y not inspected for buckets)
Rp = pd.read_pickle('/tmp/floor_rescore_points_legs.pkl'); T = D[(D.split == 'test') & (D.mkt == 'points')]
key = ['gid', 'pid', 'date', 'al']; Rp2 = Rp[key + ['FC_shipped', 'BK_shipped', 'LIVE_shipped', 'FC_clean', 'BK_clean', 'y']].copy(); Rp2['al'] = Rp2.al.astype(float)
mg = T[key + ['FC_shipped', 'BK_shipped', 'FC_clean', 'BK_clean', 'y']].merge(Rp2, on=key, suffixes=('', '_r'))
info['repro'] = dict(test_points_rows=int(len(T)), replica_rows=int(len(Rp)), merged=int(len(mg)),
    max_abs_diff={c: float(np.nanmax(np.abs(mg[c] - mg[c + '_r']))) for c in ('FC_shipped', 'BK_shipped', 'FC_clean', 'BK_clean')}, y_equal=bool((mg.y == mg.y_r).all()))
json.dump(info, open(f'{OUT}/build_info.json', 'w'), indent=1, default=str); print(json.dumps(info, indent=1, default=str)); print('DONE', round(time.time() - T0))
