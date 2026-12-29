#!/usr/bin/env python3
"""Kalshi alt spreads / alt totals: deep-rung calibration (blowout tails) both sides, + blowout-script correlation with
opponent player props. Read-only: legs_*.json (last pregame quote <=6h, settled by Kalshi public results).
Depth d = rung threshold - ladder-implied median (team margin for spreads, game total for totals), from the same snapshot.
Preregistered: two-sided per slice; BH q=0.10 over the discovery family; confirmation = games >= 2026-11-13."""
import json, collections, re, bisect
from common import *

DB = {'nfl': [(-99, 0), (0, 3.5), (3.5, 7), (7, 14), (14, 21), (21, 99)],
      'nba': [(-99, 0), (0, 3.5), (3.5, 7), (7, 14), (14, 21), (21, 99)],
      'nhl': [(-99, 0), (0, 1), (1, 2), (2, 99)]}
DT = {'nfl': [(-99, -14), (-14, -7), (-7, -3.5), (-3.5, 0), (0, 3.5), (3.5, 7), (7, 14), (14, 99)],
      'nba': [(-99, -30), (-30, -15), (-15, -7), (-7, 0), (0, 7), (7, 15), (15, 30), (30, 99)],
      'nhl': [(-99, -2), (-2, -1), (-1, 0), (0, 1), (1, 2), (2, 99)]}
def bnd(x, bs):
    for lo, hi in bs:
        if lo <= x < hi: return f'{lo:g}..{hi:g}'

def median_from(points):
    """points: list of (x, P(X > x)). Returns x where P crosses 0.5 (linear interp), after sorting by x."""
    pts = sorted(points)
    for (x0, p0), (x1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 >= p1 and p0 != p1: return x0 + (p0 - 0.5) / (p0 - p1) * (x1 - x0)
    return None

def load(lg):
    d = json.load(open(LEGS % lg)); by = collections.defaultdict(dict)
    for x in d:
        if x['mins_before'] <= 360: by[x['ticker']][x['side']] = x
    rungs = []
    for tk, s in by.items():
        if 'YES' not in s or 'NO' not in s: continue
        y, n = s['YES'], s['NO']
        if not (0 < y['ask'] < 1 and 0 < n['ask'] < 1) or y['ask'] + n['ask'] - 1 > 0.10: continue
        rungs.append(dict(tk=tk, ev=y['event'], game=game_of(y['event']), mk=y['market'], line=y['line'], ya=y['ask'], na=n['ask'],
                          mid=(y['ask'] + 1 - n['ask']) / 2, hit=y['hit'], start=y['start'][:10], player=y.get('player')))
    return rungs

def team_of(tk): return re.sub(r'\d+$', '', tk.split('-')[-1])

def main():
    out_rows = []; corr_out = []
    for lg in ('nfl', 'nba', 'nhl'):
        R = load(lg); G = collections.defaultdict(list)
        for r in R: G[r['game']].append(r)
        for g, rs in G.items():
            code = g[7:]
            sp = [r for r in rs if r['mk'] == 'SPREAD']; to = [r for r in rs if r['mk'] == 'TOTAL']
            teams = sorted({team_of(r['tk']) for r in sp})
            home = next((t for t in teams if code.endswith(t)), None)
            if sp and home:
                pts = []
                for r in sp:
                    t = -r['line']                          # team wins by > t
                    pts.append((t, r['mid']) if team_of(r['tk']) == home else (-t, 1 - r['mid']))
                m = median_from(pts)
                if m is not None:
                    for r in sp:
                        tm = m if team_of(r['tk']) == home else -m
                        r['depth'] = -r['line'] - tm; r['team_med'] = tm; r['absmain'] = abs(m)
            if to:
                M = median_from([(r['line'], r['mid']) for r in to])
                if M is not None:
                    for r in to: r['depth'] = r['line'] - M
        legs = []
        for r in R:
            if r['mk'] not in ('SPREAD', 'TOTAL') or 'depth' not in r: continue
            b = bnd(r['depth'], DB[lg] if r['mk'] == 'SPREAD' else DT[lg])
            for side, ask, hit in (('YES', r['ya'], r['hit']), ('NO', r['na'], 1 - r['hit'])):
                legs.append(dict(lg=lg, mk=r['mk'], side=side, ask=ask, hit=hit, game=r['game'], start=r['start'], band=b,
                                 mism=('bigfav' if r.get('absmain', 0) >= (7 if lg != 'nhl' else 1) else 'close') if r['mk'] == 'SPREAD' else 'all',
                                 r=(r['hit'] - r['mid']) if side == 'YES' else (r['mid'] - r['hit'])))
        sl = collections.defaultdict(list)
        for x in legs:
            sl[(lg, x['mk'], x['side'], 'depth ' + x['band'], 'all')].append(x)
            if x['mk'] == 'SPREAD': sl[(lg, x['mk'], x['side'], 'depth ' + x['band'], x['mism'])].append(x)
        for k, xs in sl.items():
            pnl = lambda r: r['hit'] - r['ask'] - FEE(r['ask']); cost = lambda r: r['ask'] + FEE(r['ask'])
            S = {nm: cluster_stats(z, pnl, cost) for nm, z in (('all', xs), ('disc', [z for z in xs if z['start'] < SPLIT]), ('conf', [z for z in xs if z['start'] >= SPLIT]))}
            out_rows.append(dict(key=list(k), avg_ask=sum(z['ask'] for z in xs) / len(xs), hit=sum(z['hit'] for z in xs) / len(xs),
                                 calib=cluster_stats(xs, lambda r: r['r']), S=S))
        # blowout-script correlation: favourite covers median+7 (NFL/NBA) / +1.5 (NHL) -> opponent players' YES rungs
        thr = 7 if lg != 'nhl' else 1.5
        props = [r for r in R if r['mk'].startswith('PROP')]
        pg = collections.defaultdict(list)
        for r in props: pg[r['game']].append(r)
        cond = []
        for g, rs in G.items():
            sp = [r for r in rs if r['mk'] == 'SPREAD' and 'depth' in r and r['team_med'] > 0]   # favourite's ladder
            if not sp: continue
            fav = team_of(sp[0]['tk'])
            deep = sorted([r for r in sp if r['depth'] >= thr], key=lambda r: r['depth'])
            if not deep: continue
            blow = deep[0]['hit']
            for p in pg.get(g, []):
                pteam = p['tk'].split('-')[2]
                side = 'fav' if pteam.startswith(fav) else 'dog'
                cond.append(dict(game=g, start=p['start'], blow=blow, side=side, mk=p['mk'], r=p['hit'] - p['mid'], mid=p['mid']))
        for side in ('fav', 'dog'):
            for mk in sorted({c['mk'] for c in cond}) + ['ALL']:
                cs = [c for c in cond if c['side'] == side and (mk == 'ALL' or c['mk'] == mk) and 0.15 <= c['mid'] <= 0.85]
                b1 = [c for c in cs if c['blow']]; b0 = [c for c in cs if not c['blow']]
                if len(b1) < 50 or len(b0) < 50: continue
                s1 = cluster_stats(b1, lambda c: c['r']); s0 = cluster_stats(b0, lambda c: c['r'])
                corr_out.append(dict(lg=lg, side=side, mk=mk, blow=s1, noblow=s0, n_blow_games=s1['games'], n_games=len({c['game'] for c in cs})))
    json.dump(dict(slices=out_rows, blowout_corr=corr_out), open(os.path.join(HERE, 'kalshi_altlines_scan.json'), 'w'), default=float)
    fam = [x for x in out_rows if x['S']['disc'] and x['S']['disc']['n'] >= 60 and x['S']['disc']['games'] >= 8]
    rej = bh([x['S']['disc']['p'] for x in fam], 0.10)
    print('family', len(fam), 'BH rejections', sum(rej))
    f = lambda s: '—' if not s else f"n={s['n']} g={s['games']} ROI {100*s['roi']:+.1f}% [{100*s['roi_lo']:+.1f},{100*s['roi_hi']:+.1f}]"
    for x, rj in zip(fam, rej):
        C = x['S']['conf']; D = x['S']['disc']
        same = C and C['n'] >= 30 and (C['mean'] > 0) == (D['mean'] > 0)
        v = ('SURVIVOR' if D['mean'] > 0 else 'AVOID(confirmed)') if rj and same and (C['lo'] > 0 or C['hi'] < 0) else \
            (('LEAD' if D['mean'] > 0 else 'AVOID(lead)') if (rj and same) or (D['p'] < .05 and same and C['p'] < .10) else 'null')
        x['verdict'] = v; x['bh'] = rj
        c = x['calib']
        print(v, x['key'], 'ask%.2f hit%.3f calib(hit-mid) %+.1f [%+.1f,%+.1f]pts' % (x['avg_ask'], x['hit'], 100*c['mean'], 100*c['lo'], 100*c['hi']), '| D', f(D), '| C', f(C), '| ALL', f(x['S']['all']))
    print('\n# blowout-script correlation: mean (hit - mid) of player YES rungs (15-85c), blowout vs not')
    for c in corr_out:
        print(c['lg'], c['side'], c['mk'], 'blowout r %+.1f [%+.1f,%+.1f] n=%d g=%d | no-blowout r %+.1f [%+.1f,%+.1f] n=%d g=%d' % (
            100*c['blow']['mean'], 100*c['blow']['lo'], 100*c['blow']['hi'], c['blow']['n'], c['blow']['games'],
            100*c['noblow']['mean'], 100*c['noblow']['lo'], 100*c['noblow']['hi'], c['noblow']['n'], c['noblow']['games']))
    json.dump(dict(slices=out_rows, blowout_corr=corr_out), open(os.path.join(HERE, 'kalshi_altlines_scan.json'), 'w'), default=float)
if __name__ == "__main__": main()
