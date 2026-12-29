"""Alt-line distribution calibration (PREREG §6). No historical NFL alt prices -> calibration only."""
import numpy as np
from scipy.stats import norm
from edge_lab.stats import clustered

KM = (-14, -10, -7, -3, 3, 7, 10, 14); KT = (-14, -10, -7, 7, 10, 14)

def ecdf_gt(train, x):
    s = np.sort(train); return 1 - np.searchsorted(s, x, side='right') / len(s)

def smooth_gt(train, x, h=0.5):
    """P(R > x) with a +-0.5 linear interpolation so shifted strikes are continuous."""
    return (ecdf_gt(train, np.asarray(x) - h) + ecdf_gt(train, np.asarray(x) + h)) / 2

def run(G, P, preds, kind):
    ks = KM if kind == 'spread' else KT
    line = G.spread_line if kind == 'spread' else G.total_line
    outcome = G.result if kind == 'spread' else G.total
    sd_ref = 13.86 if kind == 'spread' else 13.5
    pmap = {q['event']: q for q in preds}
    rows = []; per_strike = {k: dict(n=0, real=0., B=0., C=0., N=0.) for k in ks}
    for t in sorted({q['season'] for q in preds}):
        tr = (G.season < t) & (G.season >= 2007) & line.notna() & outcome.notna()
        r = (outcome[tr] - line[tr]).values; tot = G.total_line[tr].values
        sbar = r.std(); A = np.column_stack([np.ones(len(r)), tot]); coef = np.linalg.lstsq(A, np.abs(r - r.mean()), rcond=None)[0]
        mad = np.abs(r - r.mean()).mean()
        f0 = (ecdf_gt(r, -1.0) - ecdf_gt(r, 1.0)) / 2.0  # density near 0 per point
        te = G.index[(G.season == t) & line.notna() & outcome.notna()]
        for i in te:
            q = pmap.get(G.game_id[i])
            if q is None: continue
            delta = (q['p'] - q['p0']) / max(f0, 1e-3)
            scale = max(coef[0] + coef[1] * G.total_line[i], 1e-3) / mad
            ll = dict(B=0., C=0., N=0.); used = 0
            for k in ks:
                y = outcome[i] - line[i]
                if y == k: continue
                yy = float(y > k)
                pb = float(np.clip(smooth_gt(r, k), 1e-4, 1 - 1e-4))
                pc = float(np.clip(smooth_gt(r, (k - delta) / scale), 1e-4, 1 - 1e-4))
                pn = float(np.clip(1 - norm.cdf(k / sd_ref), 1e-4, 1 - 1e-4))
                for nm, pp in (('B', pb), ('C', pc), ('N', pn)):
                    ll[nm] += -(yy * np.log(pp) + (1 - yy) * np.log(1 - pp))
                s = per_strike[k]; s['n'] += 1; s['real'] += yy; s['B'] += pb; s['C'] += pc; s['N'] += pn
                used += 1
            if used:
                rows.append(dict(event=G.game_id[i], season=int(t), dBC=(ll['B'] - ll['C']) / used, dBN=(ll['N'] - ll['B']) / used))
    for k, s in per_strike.items():
        if s['n']:
            for nm in ('real', 'B', 'C', 'N'): s[nm] /= s['n']
    return rows, per_strike

def alt_tests(G, F2, scols, tcols, panels):
    from .run import walk
    tests = []; diag = {}
    for kind, cols, tid in (('spread', scols, 'A-MARGIN'), ('total', tcols, 'A-TOTAL')):
        _, preds = walk(panels[kind], F2[cols], 'ridge', 2010, .03)
        rows, ps = run(G, panels[kind], preds, kind)
        s = clustered([r['dBC'] for r in rows], [r['event'] for r in rows])
        late = [r['dBC'] for r in rows if r['season'] >= 2025]
        sn = clustered([r['dBN'] for r in rows], [r['event'] for r in rows], reps=2000)
        tests.append(dict(id=tid, market=kind + '-alt', label='CALIBRATION-ONLY', n=len(rows), games=len(rows), roi=s['roi'], ci=s['ci'], p=s['p'],
                          n25=len(late), roi25=float(np.mean(late)) if late else None, metric='mean log-loss gain per strike (B - C)', _bets=[]))
        diag[tid] = dict(per_strike=ps, normal_minus_empirical_ll=sn)
    return dict(tests=tests, diag=diag)
