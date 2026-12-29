#!/usr/bin/env python3
"""IDEA-263: Kalshi mid drift toward cal p, first vs last pre-tip tracker log, same model_generated. PAPER, read-only.
See PREREG.md. Game-clustered bootstrap B=2000 seed 20261203."""
import json, collections, datetime as dt, random, sys
import numpy as np
SEED = 20261203; B = 2000
PT = dt.timezone(dt.timedelta(hours=-8))
def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))

def build_tracker(path='research/forward_tracker/log.jsonl'):
    legs = collections.defaultdict(list)
    for l in open(path):
        d = json.loads(l)
        if d.get('bid') is None or d.get('ask') is None or d.get('cal_p') is None or d.get('model_p') is None: continue
        if not d.get('tip') or not d.get('logged_at'): continue
        if ts(d['logged_at']) >= ts(d['tip']): continue
        legs[(d['ticker'], d['side'])].append(d)
    out = []
    for k, v in legs.items():
        v.sort(key=lambda d: ts(d['logged_at']))
        by = collections.OrderedDict()
        for d in v: by.setdefault(d.get('model_generated'), []).append(d)
        best = None
        for mg, rows in by.items():
            if len(rows) < 2: continue
            span = (ts(rows[-1]['logged_at']) - ts(rows[0]['logged_at'])).total_seconds() / 3600
            if best is None or span >= best[0]: best = (span, rows)
        if best is None: continue
        rows = best[1]; f, la = rows[0], rows[-1]
        if f['bid'] <= 0 or f['ask'] >= 1 or la['bid'] <= 0 or la['ask'] >= 1: continue
        out.append(dict(sport=f['sport'], game=f"{f['sport']}|{f['game_id']}", market=f.get('market'), side=f['side'],
                        m0=(f['bid'] + f['ask']) / 2, m1=(la['bid'] + la['ask']) / 2,
                        spr0=f['ask'] - f['bid'], spr1=la['ask'] - la['bid'],
                        cal=f['cal_p'], mp=f['model_p'], span=best[0],
                        day=ts(f['tip']).astimezone(PT).date().isoformat()))
    return out

def slope(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    vx = ((x - x.mean()) ** 2).sum()
    return None if vx <= 1e-12 else float(((x - x.mean()) * (y - y.mean())).sum() / vx)

def derange(n, rng):
    if n < 2: return np.arange(n)
    while True:
        p = rng.permutation(n)
        if not (p == np.arange(n)).any(): return p

def analyze(rows, target='cal', B=B, seed=SEED):
    rng = np.random.default_rng(seed)
    m0 = np.array([r['m0'] for r in rows]); y = np.array([r['m1'] - r['m0'] for r in rows])
    p = np.array([r[target] for r in rows]); x = p - m0
    games = [r['game'] for r in rows]
    idx_by_game = collections.defaultdict(list)
    for i, g in enumerate(games): idx_by_game[g].append(i)
    gk = list(idx_by_game); idx_by_game = {g: np.array(v) for g, v in idx_by_game.items()}
    def stats(ii, mean_m0):
        xx = x[ii]; yy = y[ii]
        c = slope(xx, yy)
        p1 = slope(mean_m0 - m0[ii], yy)
        p2 = slope(p[ii][derange(len(ii), rng)] - m0[ii], yy)
        p3 = slope(xx[rng.permutation(len(ii))], yy)
        return c, p1, p2, p3
    allii = np.arange(len(rows)); mean_all = m0.mean()
    pt = stats(allii, mean_all)
    bs = []
    for _ in range(B):
        pick = rng.choice(len(gk), len(gk))
        ii = np.concatenate([idx_by_game[gk[j]] for j in pick])
        bs.append(stats(ii, m0[ii].mean()))
    bs = np.array([[np.nan if v is None else v for v in b] for b in bs], float)
    def ci(a, lo, hi):
        a = a[~np.isnan(a)]; return [round(float(np.percentile(a, lo)), 4), round(float(np.percentile(a, hi)), 4)]
    diffs = {k: bs[:, 0] - bs[:, j] for j, k in [(1, 'P1'), (2, 'P2'), (3, 'P3')]}
    r = lambda v: None if v is None else round(v, 4)
    return dict(n_legs=len(rows), n_games=len(gk), n_days=len({r_['day'] for r_ in rows}),
                days=sorted({r_['day'] for r_ in rows}),
                mean_gap=round(float(x.mean()), 4), mean_drift=round(float(y.mean()), 4),
                median_span_h=round(float(np.median([r_['span'] for r_ in rows])), 2),
                closure=r(pt[0]), closure_ci95=ci(bs[:, 0], 2.5, 97.5), closure_ci90=ci(bs[:, 0], 5, 95),
                P1_exp201_const=r(pt[1]), P1_ci95=ci(bs[:, 1], 2.5, 97.5),
                P2_other_leg_cal=r(pt[2]), P2_ci95=ci(bs[:, 2], 2.5, 97.5),
                P3_shuffled_gap=r(pt[3]), P3_ci95=ci(bs[:, 3], 2.5, 97.5),
                closure_minus_P1=r(pt[0] - pt[1]) if pt[0] is not None and pt[1] is not None else None,
                closure_minus_P1_ci95=ci(diffs['P1'], 2.5, 97.5),
                closure_minus_P2_ci95=ci(diffs['P2'], 2.5, 97.5))

def run_block(name, rows, target):
    rows = [r for r in rows if abs(r[target] - r['m0']) >= 0.05]
    out = []
    for sp in ['nba', 'ncaab', 'nhl', 'nfl']:
        rr = [r for r in rows if r['sport'] == sp]
        if len(rr) < 20:
            out.append(dict(block=name, sport=sp, target=target, n_legs=len(rr), n_games=len({r['game'] for r in rr}), note='n<20, not scored'))
            continue
        o = analyze(rr, target); o.update(block=name, sport=sp, target=target)
        g = o['n_games']
        passes = (o['closure'] is not None and o['closure'] > 0.2 and o['closure_ci95'][0] > 0
                  and o['closure_minus_P1_ci95'][0] > 0 and g >= 100)
        o['pass'] = passes
        out.append(o)
    return out

if __name__ == '__main__':
    T = build_tracker()
    res = []
    res += run_block('primary', T, 'cal')
    res += run_block('S1_clean_book_spread<=10c', [r for r in T if r['spr0'] <= 0.10 and r['spr1'] <= 0.10], 'cal')
    res += run_block('S2_span>=3h', [r for r in T if r['span'] >= 3], 'cal')
    res += run_block('S3_model_p_target', T, 'mp')
    json.dump(res, open(sys.argv[1] if len(sys.argv) > 1 else 'results.json', 'w'), indent=1)
    for o in res: print(json.dumps(o))
