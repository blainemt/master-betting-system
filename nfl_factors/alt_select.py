"""PREREG_ALT_DIST §2 engine selection: walk-forward per-season strike log loss, K vs R vs N."""
import json
import numpy as np
from . import alt_dist as A
from .alt import smooth_gt

OFF = np.arange(.5, 18, 1.0)
NAMES = ('N', 'R0', 'R', 'K', 'K8', 'B')   # PREREG A1 simplicity order

def run():
    g = A.games(); out = {}
    for market, lc, oc, sup, sdt in (('SPREAD', 'spread_line', 'result', A.SUPPORT, 12.5), ('TOTAL', 'total_line', 'total', A.TSUPPORT, 13.0)):
        res = {}
        for t in range(2015, 2027):
            tr = g[(g.season < t) & (g.season >= t - 8)].dropna(subset=[lc]); te = g[g.season == t].dropna(subset=[lc])
            if te.empty: continue
            L, Y = tr[lc].values, tr[oc].values
            if market == 'SPREAD': L, Y = np.r_[L, -L], np.r_[Y, -Y]
            r = Y - L; sd = r.std(); cache = {}
            ll = {k: [] for k in NAMES}; cache8 = {}
            for line, y in zip(te[lc].values, te[oc].values):
                xs = np.r_[line - OFF, line + OFF]; yy = (y > xs).astype(float)
                if line not in cache: cache[line] = A.kernel_pmf(L, Y, line, sup, sdt)
                pk = np.array([cache[line][sup > x].sum() for x in xs])
                if line not in cache8: cache8[line] = A.kernel_pmf(L, Y, line, sup, sdt, neff=1500)
                pk8 = np.array([cache8[line][sup > x].sum() for x in xs])
                pr = smooth_gt(r, xs - line)
                rs = np.sort(r); p0 = 1 - np.searchsorted(rs, xs - line, side='right') / len(rs)
                from scipy.stats import norm
                pn = 1 - norm.cdf((xs - line) / sd)
                for k, p in (('K', pk), ('R', pr), ('R0', p0), ('N', pn), ('K8', pk8), ('B', .5 * pk8 + .5 * pr)):
                    p = np.clip(p, 1e-4, 1 - 1e-4); ll[k].append(float(np.mean(-(yy * np.log(p) + (1 - yy) * np.log(1 - p)))))
            res[t] = {k: float(np.mean(v)) for k, v in ll.items()} | dict(n=len(te), sd=float(sd))
        sel = {k: float(np.mean([res[t][k] for t in res if t <= 2024])) for k in NAMES}
        late = {k: float(np.mean([res[t][k] for t in res if t >= 2025])) for k in NAMES}
        best = min(sel, key=sel.get)
        for simpler in NAMES:                         # A1 order, simplest first
            if sel[simpler] - sel[best] <= .0005: best = simpler; break
        out[market] = dict(by_season=res, select_2015_2024=sel, confirm_2025_26=late, choice=best)
    return out

if __name__ == '__main__':
    o = run(); print(json.dumps({m: dict(sel=v['select_2015_2024'], late=v['confirm_2025_26'], choice=v['choice']) for m, v in o.items()}, indent=1))
    json.dump(o, open(A.ROOT / 'research/nfl_factors/alt_select.json', 'w'), indent=1)
