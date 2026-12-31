#!/usr/bin/env python3
"""CLA-977 build step: extended run-status panel for the S951-1 follow-through.

Reads (read-only): research/forward_tracker/{runs.jsonl,log.jsonl} and CLA-951_scripts/p951.jsonl.
Does NOT read results.jsonl. Outcomes (y) come only from p951.jsonl, which holds pre-seal legs only
(game date <= 2026-12-26 PT). Legs dated 2026-12-27 or later are written without any outcome field.
Writes: CLA-977_scripts/p977.jsonl (pre-seal, with y), f977.jsonl (forward, quotes only).
New versus CLA-951: several decision horizons, the previous quote (direction and type of the last change),
first-listing marks, churn with first listings removed, and game-level churn.
No database is opened. Standard library only.
"""
import json, bisect, collections
from datetime import datetime, timezone, timedelta

ROOT = '/workspace/master-betting'
FT = ROOT + '/research/forward_tracker'
P951 = ROOT + '/research/claude_architect/reports/CLA-951_scripts/p951.jsonl'
OUT = ROOT + '/research/claude_architect/reports/CLA-977_scripts'
SEAL = '2026-12-27'
PT = timezone(timedelta(hours=-8))
HORIZONS = (30, 60, 90, 120, 180)


def ep(s):
    try:
        return datetime.fromisoformat(s).timestamp()
    except Exception:
        return None


def pt_date(t):
    return datetime.fromtimestamp(t, PT).strftime('%Y-%m-%d')


runs = []
for ln in open(FT + '/runs.jsonl'):
    try:
        r = json.loads(ln)
    except Exception:
        continue
    t = ep(r.get('run_at'))
    if t is None:
        continue
    runs.append((t, r.get('by_sport') or {}))
runs.sort(key=lambda x: x[0])
run_t = collections.defaultdict(list)
cand = {}
for t, bs in runs:
    for s, n in bs.items():
        run_t[s].append(t)
        cand[(s, int(t))] = n
run_set = set(int(t) for t, _ in runs)

legs = {}
bad = 0
for ln in open(FT + '/log.jsonl', errors='replace'):
    try:
        r = json.loads(ln)
    except Exception:
        bad += 1
        continue
    t = ep(r.get('logged_at'))
    tip = ep(r.get('tip'))
    if t is None or tip is None or not r.get('leg'):
        bad += 1
        continue
    L = legs.get(r['leg'])
    if L is None:
        L = legs[r['leg']] = {'s': r.get('sport'), 'mk': r.get('market'), 'side': r.get('side'), 'pl': r.get('player'),
                              'g': r.get('game_id'), 'tip': tip, 'tk': r.get('ticker'), 'rows': []}
    L['tip'] = tip
    L['rows'].append((t, r.get('ask'), r.get('bid'), r.get('model_p'), r.get('cal_p')))

app = collections.Counter()
first = collections.Counter()
gapp = collections.Counter()
gfirst = collections.Counter()
g_first_times = collections.defaultdict(list)
for lk, L in legs.items():
    L['rows'].sort(key=lambda x: x[0])
    s, g = L['s'], L['g']
    g_first_times[(s, g)].append(L['rows'][0][0])
    for i, row in enumerate(L['rows']):
        ti = int(row[0])
        if ti in run_set:
            app[(s, ti)] += 1
            gapp[(s, g, ti)] += 1
            if i == 0:
                first[(s, ti)] += 1
                gfirst[(s, g, ti)] += 1
for k in g_first_times:
    g_first_times[k].sort()

y951 = {}
for ln in open(P951):
    r = json.loads(ln)
    if r['d'] >= SEAL:
        raise SystemExit('seal breach in p951')
    y951[r['l']] = (r.get('y'), r.get('void', 0))


def two(a, b):
    return a is not None and b is not None and b >= 0.30 and 0 < a < 1 and b <= a


npre = nfwd = 0
fp = open(OUT + '/p977.jsonl', 'w')
ff = open(OUT + '/f977.jsonl', 'w')
for lk, L in legs.items():
    s, g = L['s'], L['g']
    ts = run_t.get(s) or []
    times = [r[0] for r in L['rows']]
    d = pt_date(L['tip'])
    H = {}
    for hz in HORIZONS:
        T = L['tip'] - hz * 60
        qi = bisect.bisect_right(times, T) - 1
        if qi < 0:
            continue
        i = bisect.bisect_right(ts, T) - 1
        if i < 0:
            continue
        tr = ts[i]
        tri = int(tr)
        q = L['rows'][qi]
        if q[1] is None:
            continue
        pq = L['rows'][qi - 1] if qi > 0 else None
        c = cand.get((s, tri)) or 0
        a_ = app.get((s, tri), 0)
        f_ = first.get((s, tri), 0)
        ch = a_ / c if c else None
        chx = (a_ - f_) / (c - f_) if (c - f_) > 0 else None
        gl = bisect.bisect_right(g_first_times[(s, g)], tr)
        gl_before = bisect.bisect_left(g_first_times[(s, g)], tr)
        ga = gapp.get((s, g, tri), 0)
        gf = gfirst.get((s, g, tri), 0)
        gch = ga / gl if gl else None
        gchx = (ga - gf) / gl_before if gl_before else None
        if pq is None:
            ct = 'F'
        elif (q[1], q[2]) != (pq[1], pq[2]):
            ct = 'Q'
        else:
            ct = 'M'
        dm = None
        if pq is not None and two(q[1], q[2]) and two(pq[1], pq[2]):
            dm = round((q[1] + q[2]) / 2 - (pq[1] + pq[2]) / 2, 4)
        H[str(hz)] = {'a': q[1], 'b': q[2], 'ct': ct, 'dm': dm, 'chg': int(int(q[0]) == tri), 'tr': tri,
                      'ch': ch, 'chx': chx, 'gch': gch, 'gchx': gchx, 'gl': gl,
                      'lg': round((T - tr) / 60, 1), 'qa': round((T - q[0]) / 60, 1),
                      'hr': datetime.fromtimestamp(tr, PT).hour, 'nq': qi + 1}
    if not H:
        continue
    if L['pl']:
        cls = 'yes_floor' if L['side'] == 'yes' else 'no_ceiling'
    else:
        mk = (L['mk'] or '')
        cls = 'total' if 'total' in mk else ('spread' if 'spread' in mk else ('ml' if 'money' in mk else 'other'))
    row = {'l': lk, 's': s, 'mk': L['mk'], 'side': L['side'], 'cls': cls, 'g': g, 'd': d, 'pl': L['pl'],
           'tiph': datetime.fromtimestamp(L['tip'], PT).hour, 'h': H}
    if d >= SEAL:
        ff.write(json.dumps(row, separators=(',', ':')) + '\n')
        nfwd += 1
    else:
        yv = y951.get(lk)
        if yv is None or yv[0] is None:
            continue
        row['y'] = yv[0]
        fp.write(json.dumps(row, separators=(',', ':')) + '\n')
        npre += 1
fp.close()
ff.close()
print(json.dumps({'runs': len(runs), 'legs': len(legs), 'bad_lines': bad, 'pre_rows_with_y': npre, 'fwd_rows_no_y': nfwd}))
