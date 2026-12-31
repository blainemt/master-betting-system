#!/usr/bin/env python3
"""CLA-951 build step: run-level source status panel.

Reads (read-only): research/forward_tracker/{runs.jsonl,log.jsonl,results.jsonl}.
Writes: CLA-951_scripts/p951.jsonl (graded legs, game date <= 2026-12-26 PT)
        CLA-951_scripts/fwd951.jsonl (legs with game date >= 2026-12-27 PT, NO outcome joined)
        CLA-951_scripts/runs951.jsonl (per run x sport health row)
Seal: results rows are only kept for tickers whose game date is before SEAL; later rows are skipped unread.
Decision time T = tip - 60 min. "This run" = the last logger run covering the leg's sport at or before T.
No database is opened. Standard library only.
"""
import json, bisect, collections, statistics, sys
from datetime import datetime, timezone, timedelta

ROOT = '/workspace/master-betting'
FT = ROOT + '/research/forward_tracker'
OUT = ROOT + '/research/claude_architect/reports/CLA-951_scripts'
SEAL = '2026-12-27'
PT = timezone(timedelta(hours=-8))
HORIZON = 3600


def ep(s):
    try:
        return datetime.fromisoformat(s).timestamp()
    except Exception:
        return None


def pt_date(t):
    return datetime.fromtimestamp(t, PT).strftime('%Y-%m-%d')


# ---- runs
runs = []
for ln in open(FT + '/runs.jsonl'):
    try:
        r = json.loads(ln)
    except Exception:
        continue
    t = ep(r.get('run_at'))
    if t is None:
        continue
    runs.append((t, r.get('by_sport') or {}, r.get('candidates'), r.get('appended')))
runs.sort(key=lambda x: x[0])
run_t_by_sport = collections.defaultdict(list)
cand = {}
for t, bs, c, a in runs:
    for s, n in bs.items():
        run_t_by_sport[s].append(t)
        cand[(s, int(t))] = n
run_times_all = set(int(t) for t, _, _, _ in runs)

# ---- log
legs = {}
app = collections.Counter()
games = {}
nrows = bad = matched = 0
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
    nrows += 1
    s = r.get('sport')
    if int(t) in run_times_all:
        matched += 1
        app[(s, int(t))] += 1
    gk = (s, r.get('game_id'))
    g = games.get(gk)
    if g is None:
        games[gk] = [tip, t]
    else:
        if t < g[1]:
            g[1] = t
    L = legs.get(r['leg'])
    if L is None:
        L = legs[r['leg']] = {'s': s, 'mk': r.get('market'), 'side': r.get('side'), 'pl': r.get('player'),
                              'g': r.get('game_id'), 'tip': tip, 'tk': r.get('ticker'), 'th': r.get('threshold'),
                              'rows': []}
    L['tip'] = tip
    L['rows'].append((t, r.get('ask'), r.get('bid'), r.get('cal_p')))

# ---- per run x sport health
games_by_sport = collections.defaultdict(list)
for (s, gid), (tip, first) in games.items():
    games_by_sport[s].append((first, tip))
health = {}
rows_out = []
for s, ts in run_t_by_sport.items():
    prev = None
    for t in ts:
        ng = sum(1 for first, tip in games_by_sport[s] if first <= t < tip)
        c = cand[(s, int(t))]
        a = app.get((s, int(t)), 0)
        h = {'s': s, 't': t, 'd': pt_date(t), 'hr': datetime.fromtimestamp(t, PT).hour, 'cand': c, 'app': a,
             'churn': (a / c if c else None), 'ng': ng, 'cpg': (c / ng if ng else None),
             'pgap': ((t - prev) / 60 if prev else None)}
        health[(s, int(t))] = h
        rows_out.append(h)
        prev = t
# expanding median of candidates-per-game, as of each run date (runs on earlier dates only)
for s, ts in run_t_by_sport.items():
    hist = []
    cur_d = None
    pend = []
    med = None
    for t in ts:
        h = health[(s, int(t))]
        if h['d'] != cur_d:
            hist.extend(pend)
            pend = []
            cur_d = h['d']
            med = statistics.median(hist) if len(hist) >= 10 else None
        h['cpg_med'] = med
        h['cpgr'] = (h['cpg'] / med if (med and h['cpg'] is not None) else None)
        if h['cpg'] is not None:
            pend.append(h['cpg'])
with open(OUT + '/runs951.jsonl', 'w') as fh:
    for h in rows_out:
        fh.write(json.dumps(h, separators=(',', ':')) + '\n')

# ---- leg first-seen per game (listed legs at T)
first_by_game = collections.defaultdict(list)
for lk, L in legs.items():
    L['rows'].sort(key=lambda x: x[0])
    first_by_game[(L['s'], L['g'])].append(L['rows'][0][0])
for k in first_by_game:
    first_by_game[k].sort()

# ---- as-of features
pre, fwd = [], []
for lk, L in legs.items():
    T = L['tip'] - HORIZON
    q = None
    for row in L['rows']:
        if row[0] <= T:
            q = row
        else:
            break
    if q is None:
        continue
    s = L['s']
    ts = run_t_by_sport.get(s) or []
    i = bisect.bisect_right(ts, T) - 1
    if i < 0:
        continue
    tr = ts[i]
    h = health[(s, int(tr))]
    ask, bid = q[1], q[2]
    if ask is None:
        continue
    n6 = i + 1 - bisect.bisect_right(ts, T - 6 * 3600)
    gl = bisect.bisect_right(first_by_game[(s, L['g'])], T)
    d = pt_date(L['tip'])
    if L['pl']:
        cls = 'yes_floor' if L['side'] == 'yes' else 'no_ceiling'
    else:
        mk = (L['mk'] or '')
        cls = 'total' if 'total' in mk else ('spread' if 'spread' in mk else ('ml' if 'money' in mk else 'other'))
    row = {'l': lk, 'tk': L['tk'], 's': s, 'mk': L['mk'], 'side': L['side'], 'cls': cls, 'g': L['g'], 'd': d,
           'pl': L['pl'], 'a': ask, 'b': bid, 'cp': q[3],
           'qa': round((T - q[0]) / 60, 1), 'lg': round((T - tr) / 60, 1), 'ch': h['churn'], 'cpg': h['cpg'],
           'cpgr': h['cpgr'], 'pg': h['pgap'], 'n6': n6, 'chg': int(int(q[0]) == int(tr)), 'gl': gl, 'hr': h['hr'],
           'nq': sum(1 for r in L['rows'] if r[0] <= T)}
    (fwd if d >= SEAL else pre).append(row)

# ---- outcomes: only tickers of pre-seal legs are ever kept
allowed = set(r['tk'] for r in pre)
res = {}
for ln in open(FT + '/results.jsonl', errors='replace'):
    i = ln.find('"ticker":"')
    if i < 0:
        continue
    j = ln.find('"', i + 10)
    tk = ln[i + 10:j]
    if tk not in allowed:
        continue  # sealed or untracked: skipped without parsing
    try:
        r = json.loads(ln)
    except Exception:
        continue
    res[tk] = r.get('result')
n_void = n_nores = 0
with open(OUT + '/p951.jsonl', 'w') as fh:
    for r in pre:
        rs = res.get(r['tk'])
        if rs in ('yes', 'no'):
            r['y'] = int(rs == r['side'])
        elif rs is None or rs == '':
            n_nores += 1
            continue
        else:
            r['y'] = None
            r['void'] = 1
            n_void += 1
        fh.write(json.dumps(r, separators=(',', ':')) + '\n')
with open(OUT + '/fwd951.jsonl', 'w') as fh:
    for r in fwd:
        fh.write(json.dumps(r, separators=(',', ':')) + '\n')
print(json.dumps({'runs': len(runs), 'log_rows': nrows, 'bad_lines': bad, 'rows_matched_to_run': matched,
                  'legs': len(legs), 'pre_legs_asof': len(pre), 'fwd_legs_asof': len(fwd), 'void': n_void,
                  'no_result': n_nores, 'pre_dates': sorted(set(r['d'] for r in pre))[:1] + sorted(set(r['d'] for r in pre))[-1:],
                  'fwd_dates': sorted(set(r['d'] for r in fwd))}))
