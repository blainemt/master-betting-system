"""CLA-535 S4: NCAAF tempo (situation-neutral seconds between running-clock snaps) and no-huddle tag rate from ESPN
summaries data/raw/cfb/summary/*[0-9].json, linked to the DraftKings close in the same file (pickcenter).
Holdout: games with Pacific date >= 2026-12-27 skipped before plays are read. Writes res_ncaaf535.json.
"""
import json, glob, math, collections, datetime
import numpy as np

S = '/workspace/master-betting/research/claude_architect/reports/CLA-535_scripts/'
HOLD = '2026-12-27'
RUNNING = {'Rush', 'Pass Reception', 'Rushing Touchdown', 'Passing Touchdown'}
SNAP = RUNNING | {'Pass Incompletion', 'Sack', 'Pass Interception Return', 'Fumble Recovery (Own)', 'Fumble Recovery (Opponent)'}


def secs(c):
    try:
        m, s = c.split(':'); return int(m) * 60 + int(s)
    except Exception:
        return None


def ptd(iso):
    return (datetime.datetime.strptime(iso[:16], '%Y-%m-%dT%H:%M') - datetime.timedelta(hours=8)).strftime('%Y-%m-%d')


G = []; skipped = 0
for f in sorted(glob.glob('/workspace/master-betting/data/raw/cfb/summary/*[0-9].json')):
    try:
        d = json.load(open(f))
    except Exception:
        continue
    comp = d['header']['competitions'][0]
    if ptd(comp['date']) >= HOLD:
        skipped += 1; continue
    teams = {c['team']['id']: c for c in comp['competitors']}
    if len(teams) != 2:
        continue
    pc = (d.get('pickcenter') or [{}])[0]
    T = {tid: {'snaps': 0, 'nh': 0, 'gaps': [], 'pts': float(c.get('score') or 0), 'ha': c['homeAway']} for tid, c in teams.items()}
    for dv in (d.get('drives') or {}).get('previous', []):
        tid = (dv.get('team') or {}).get('id')
        if tid not in T:
            continue
        last = None
        for p in dv.get('plays', []):
            ty = p.get('type', {}).get('text'); per = p.get('period', {}).get('number'); ck = secs(p.get('clock', {}).get('displayValue', ''))
            if ty in SNAP:
                T[tid]['snaps'] += 1
                T[tid]['nh'] += 'no huddle' in (p.get('text') or '').lower()
                hs, as_ = p.get('homeScore') or 0, p.get('awayScore') or 0
                diff = (hs - as_) if T[tid]['ha'] == 'home' else (as_ - hs)
                neutral = per in (1, 2, 3) and abs(diff) <= 14 and not (per == 2 and ck is not None and ck <= 120)
                if last and neutral and last[0] == per and last[2] in RUNNING and ck is not None and last[1] is not None and 0 < last[1] - ck <= 60:
                    T[tid]['gaps'].append(last[1] - ck)
                last = (per, ck, ty)
            else:
                last = None
    G.append({'gid': d['header']['id'], 'd': ptd(comp['date']), 'ts': comp['date'], 'ou': pc.get('overUnder'), 'T': T})
G.sort(key=lambda g: g['ts'])
OUT = {'games': len(G), 'skipped_holdout': skipped, 'with_total': sum(g['ou'] is not None for g in G),
       'snaps': sum(t['snaps'] for g in G for t in g['T'].values()), 'nh_tags': sum(t['nh'] for g in G for t in g['T'].values()),
       'mean_gap': float(np.mean([x for g in G for t in g['T'].values() for x in t['gaps']]))}
hist = collections.defaultdict(list); rows = []
for g in G:
    fe = {}
    for tid, t in g['T'].items():
        h = hist[tid]
        if len(h) >= 3:
            fe[tid] = {'gap': float(np.mean([x for hh in h for x in hh['gaps']] or [np.nan])), 'snaps': float(np.mean([hh['snaps'] for hh in h]))}
    if len(fe) == 2 and g['ou'] is not None and all(not math.isnan(v['gap']) for v in fe.values()):
        tot = sum(t['pts'] for t in g['T'].values())
        rows.append({'d': g['d'], 'res': tot - g['ou'], 'ou': g['ou'], 'pace': -sum(v['gap'] for v in fe.values()),
                     'snaps_idx': sum(v['snaps'] for v in fe.values()), 'snaps_real': sum(t['snaps'] for t in g['T'].values())})
    for tid, t in g['T'].items():
        hist[tid].append(t)


def slope(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float); z = (x - x.mean()) / x.std()
    X = np.column_stack([np.ones_like(z), z]); b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b
    Xi = np.linalg.inv(X.T @ X); V = Xi @ (X.T * e ** 2) @ X @ Xi
    return {'b_per_sd': float(b[1]), 'se': float(math.sqrt(V[1, 1])), 'z': float(b[1] / math.sqrt(V[1, 1])), 'n': len(x)}


# persistence: teams with 6+ games, split half by parity
xs, ys = [], []
for tid, h in hist.items():
    if len(h) >= 6:
        a = [x for hh in h[0::2] for x in hh['gaps']]; b = [x for hh in h[1::2] for x in hh['gaps']]
        if len(a) >= 30 and len(b) >= 30:
            xs.append(np.mean(a)); ys.append(np.mean(b))
r = float(np.corrcoef(xs, ys)[0, 1]) if len(xs) > 3 else None
OUT['persistence_gap'] = {'teams': len(xs), 'r_half': r, 'sb': 2 * r / (1 + r) if r is not None else None}
OUT['link_rows'] = len(rows)
if len(rows) > 20:
    OUT['pace_vs_total_residual'] = slope([r['pace'] for r in rows], [r['res'] for r in rows])
    OUT['pace_vs_realised_snaps'] = slope([r['pace'] for r in rows], [r['snaps_real'] for r in rows])
    OUT['pace_corr_close_total'] = float(np.corrcoef([r['pace'] for r in rows], [r['ou'] for r in rows])[0, 1])
    xs2 = sorted(r['pace'] for r in rows); c1, c2 = xs2[len(xs2) // 3], xs2[2 * len(xs2) // 3]
    OUT['terciles'] = [{'n': len(c), 'mean_res': float(np.mean([r['res'] for r in c])), 'over17': float(np.mean([r['res'] >= 17 for r in c])),
                        'under17': float(np.mean([r['res'] <= -17 for r in c]))}
                       for c in ([r for r in rows if r['pace'] < c1], [r for r in rows if c1 <= r['pace'] < c2], [r for r in rows if r['pace'] >= c2])]
    OUT['date_range'] = [rows[0]['d'], rows[-1]['d']]
json.dump(OUT, open(S + 'res_ncaaf535.json', 'w'), indent=1)
print(json.dumps(OUT, indent=1))
