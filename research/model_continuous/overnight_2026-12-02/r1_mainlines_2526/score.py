"""R1 scorer (frozen per PREREG.md, commit 93dd3b23e). --dry replaces outcomes with Bernoulli(ask) draws for code testing only."""
import json, os, sys, math, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H)); from common import *
DRY = '--dry' in sys.argv; OUTD = os.path.join(H, 'dry' if DRY else 'out'); os.makedirs(OUTD, exist_ok=True)
def load():
    U = pd.read_parquet(os.path.join(H, 'universe.parquet')); U = U[U.need_candle]
    q = {}
    for l in open(os.path.join(H, 'cache', 'candles.jsonl')):
        d = json.loads(l); q[d['ticker']] = d['c']
    rows = []
    for r in U.itertuples():
        cs = [c for c in q.get(r.ticker, []) if c['ts'] <= r.start_ts and c['bid'] is not None and c['ask'] is not None]
        if not cs: continue
        c = max(cs, key=lambda c: c['ts']); bid, ask = float(c['bid']), float(c['ask'])
        if not (0 < bid <= ask < 1): continue
        for side, a, y, p in (('YES', ask, r.y, r.model_p), ('NO', 1 - bid, 1 - r.y, 1 - r.model_p)):
            if 0.02 <= a <= 0.98: rows.append(dict(league=r.league, fam=r.family, side=side, ticker=r.ticker, g=r.gid, date=r.date, a=a, y=y, m=p, sel=r.sel, line=r.line, spread=ask - bid))
    D = pd.DataFrame(rows).drop_duplicates(['ticker', 'side'])
    if DRY: D['y'] = (np.random.default_rng(1).random(len(D)) < D.a).astype(int)
    D['test'] = D.date >= '2026-01-15'; return D
if __name__ == '__main__':
    D = load(); D.to_parquet(os.path.join(OUTD, 'sides.parquet'))
    meta = dict(n=len(D), games=int(D.g.nunique()), train=int((~D.test).sum()), test=int(D.test.sum()), test_games=int(D[D.test].g.nunique()), test_dates=int(D[D.test].date.nunique()),
                train_dates=int(D[~D.test].date.nunique()), by=D.groupby(['league', 'fam', 'side', 'test']).size().reset_index().values.tolist())
    rec = []; rel = []; cal = []
    def add(cell, stat, r, extra=None):
        d = dict(cell=cell, stat=stat, est=r['est'], lo=r['lo'], hi=r['hi'], p=r['p'], n=r['n'], n_games=r['n_games']); d.update(extra or {}); rec.append(d)
    for (lg, fam, side), d in D.groupby(['league', 'fam', 'side']):
        cell = f'{lg}|{fam}|{side}'; tr, te = d[~d.test], d[d.test]
        if len(tr) < 50 or len(te) < 50: continue
        ya, ga = te.y.values, te.g.values
        add(cell, 'hit_minus_ask_pts', cboot((te.y - te.a) * 100, ga), dict(hit=te.y.mean(), ask=te.a.mean(), model=te.m.mean()))
        c = (tr.y - tr.a).mean(); po = np.clip(te.a + c, .005, .995)
        add(cell, 'C_off_dBrier', cboot(brier(po, ya) - brier(te.a, ya), ga), dict(c=c)); add(cell, 'C_off_dLogloss', cboot(ll(po, ya) - ll(te.a, ya), ga))
        bl = logfit(logit(tr.a), tr.y); pl = logpred(bl, logit(te.a))
        add(cell, 'C_lin_dBrier', cboot(brier(pl, ya) - brier(te.a, ya), ga), dict(a0=bl[0], b=bl[1])); add(cell, 'C_lin_dLogloss', cboot(ll(pl, ya) - ll(te.a, ya), ga))
        add(cell, 'M_dBrier', cboot(brier(te.m, ya) - brier(te.a, ya), ga), dict(M_dLL=float((ll(te.m, ya) - ll(te.a, ya)).mean())))
        Xtr = np.column_stack([logit(tr.a), logit(tr.m)]); bb = logfit(Xtr, tr.y); lo, hi, se = boot_coef(Xtr, tr.y.values, tr.g.values, 2)
        pb = logpred(bb, np.column_stack([logit(te.a), logit(te.m)]))
        z = bb[2] / se if se > 0 else 0; pz = float(2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2)))))
        rec.append(dict(cell=cell, stat='Blend_b2_model_coef', est=bb[2], lo=lo, hi=hi, p=pz, n=len(tr), n_games=int(tr.g.nunique()), b1=bb[1]))
        add(cell, 'Blend_vs_Clin_dBrier', cboot(brier(pb, ya) - brier(pl, ya), ga), dict(dLL=float((ll(pb, ya) - ll(pl, ya)).mean())))
        sel = (pb - te.a - fee(te.a)) > 0; x = te[sel]
        add(cell, 'edge_r_cents', cboot((x.y - x.a - fee(x.a)) * 100, x.g) if len(x) else dict(est=None, lo=None, hi=None, p=1.0, n=0, n_games=0))
        for lo_, hi_ in [(.02, .1), (.1, .2), (.2, .3), (.3, .4), (.4, .5), (.5, .6), (.6, .7), (.7, .8), (.8, .825), (.825, .85), (.85, .9), (.9, .981)]:
            x = te[(te.a >= lo_) & (te.a < hi_)]
            if len(x): r = cboot((x.y - x.a) * 100, x.g); rel.append(dict(cell=cell, band=f'{lo_:.3f}-{min(hi_, .98):.3f}', n=len(x), n_games=r['n_games'], hit=x.y.mean(), ask=x.a.mean(), model=x.m.mean(), hit_minus_ask=r['est'], lo=r['lo'], hi=r['hi']))
        for a_ in (.75, .80, .825, .85, .90, .95): cal.append(dict(cell=cell, ask=a_, C_lin_p=float(logpred(bl, logit(np.array([a_])))[0]), C_off_p=a_ + c))
        x = te[(te.a >= .75) & (te.m >= .80)]
        if len(x): r = cboot((x.y - x.a) * 100, x.g); rel.append(dict(cell=cell, band='FLOOR80 ask>=.75&model>=.80', n=len(x), n_games=r['n_games'], hit=x.y.mean(), ask=x.a.mean(), model=x.m.mean(), hit_minus_ask=r['est'], lo=r['lo'], hi=r['hi']))
    for lg, d in D.groupby('league'):
        tr, te = d[~d.test], d[d.test]; ya, ga = te.y.values, te.g.values
        add(f'{lg}|POOLED', 'hit_minus_ask_pts', cboot((te.y - te.a) * 100, ga), dict(hit=te.y.mean(), ask=te.a.mean()))
        bl = logfit(logit(tr.a), tr.y); pl = logpred(bl, logit(te.a)); add(f'{lg}|POOLED', 'C_lin_dBrier', cboot(brier(pl, ya) - brier(te.a, ya), ga), dict(a0=bl[0], b=bl[1]))
        bb = logfit(np.column_stack([logit(tr.a), logit(tr.m)]), tr.y); pb = logpred(bb, np.column_stack([logit(te.a), logit(te.m)]))
        add(f'{lg}|POOLED', 'Blend_vs_Clin_dBrier', cboot(brier(pb, ya) - brier(pl, ya), ga), dict(b2=bb[2]))
    for lg, d in D.groupby('league'):  # Amendment A1: scout #161 gate
        te = d[d.test]; x = te[np.minimum(te.m, te.a) >= .80]
        add(f'{lg}|MIN_MODEL_ASK>=.80', 'hit_minus_ask_pts', cboot((x.y - x.a) * 100, x.g), dict(hit=x.y.mean(), ask=x.a.mean(), model=x.m.mean(), hit_over_ask=x.y.mean() / x.a.mean()))
        add(f'{lg}|MIN_MODEL_ASK>=.80', 'hit_minus_min_pts', cboot((x.y - np.minimum(x.m, x.a)) * 100, x.g))
    R = pd.DataFrame(rec); R['p'] = R.p.fillna(1.0); R['holm_p'] = holm(R.p.values); meta['holm_family'] = len(R)
    R.to_csv(os.path.join(OUTD, 'results.csv'), index=False); pd.DataFrame(rel).to_csv(os.path.join(OUTD, 'reliability_test.csv'), index=False); pd.DataFrame(cal).to_csv(os.path.join(OUTD, 'calibrated_p.csv'), index=False)
    json.dump(meta, open(os.path.join(OUTD, 'meta.json'), 'w'), indent=1, default=str)
    pd.set_option('display.width', 250); print({k: v for k, v in meta.items() if k != 'by'}); print(R.round(4).to_string())
