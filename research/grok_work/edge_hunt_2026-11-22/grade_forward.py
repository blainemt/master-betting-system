#!/usr/bin/env python3
"""Grade preregistered forward cohorts P1 (NFL longshot NO) and P2 (sacks). Paper only. Prints and writes forward_grades.json."""
import json, glob, os, math, urllib.request, collections, datetime as dt
H = os.path.dirname(os.path.abspath(__file__))
out = {'graded_at': dt.datetime.now().isoformat()}
# P1
try:
    L = json.load(open(f'{H}/legs_nfl.json'))
    sel = [x for x in L if x['side'] == 'NO' and 0.10 <= x['ask'] < 0.30 and x['mins_before'] <= 360 and x['start'] >= '2026-11-22T21:00' and x['start'] <= '2026-12-09']
    n = len(sel)
    if n:
        h = sum(x['hit'] for x in sel); c = [x['ask'] + 0.07 * x['ask'] * (1 - x['ask']) for x in sel]
        g = collections.defaultdict(list)
        for x, ci in zip(sel, c): g[(x['event'], x['player'])].append(x['hit'] - ci)
        tot = [sum(v) for v in g.values()]; m = sum(x['hit'] - ci for x, ci in zip(sel, c)) / n
        se = math.sqrt(sum((t - m * len(v)) ** 2 for t, v in zip(tot, g.values()))) / n
        out['P1'] = dict(n=n, hit=h / n, cost=sum(c) / n, roi=(h - sum(c)) / sum(c), lb90=m - 1.2816 * se, go=n >= 200 and m - 1.2816 * se > 0)
    else: out['P1'] = dict(n=0)
except Exception as e: out['P1'] = dict(error=str(e))
# P2
seen = {}
for f in sorted(glob.glob(f'{H}/sacks_forward_*.json')):
    d = json.load(open(f)); fz = d['frozen_at_local']
    for x in d['legs']:
        k = (x['espn_event'], x['player'])
        if k in seen: continue
        froz = dt.datetime.strptime(fz, '%Y%m%d_%H%M').astimezone()
        if froz >= dt.datetime.fromisoformat(x['start_utc'].replace('Z', '+00:00')): continue
        seen[k] = x
box = {}
def sacks(ev):
    if ev not in box:
        try:
            with urllib.request.urlopen(f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={ev}', timeout=30) as r: d = json.load(r)
            if not d['header']['competitions'][0]['status']['type']['completed']: box[ev] = None; return None
            m = {}
            for t in d['boxscore']['players']:
                for s in t['statistics']:
                    if s['name'] == 'defensive':
                        i = s['labels'].index('SACKS')
                        for a in s['athletes']: m[a['athlete']['displayName']] = float(a['stats'][i] or 0)
            box[ev] = m
        except Exception: box[ev] = None
    return box[ev]
rows = []
for (ev, pl), x in seen.items():
    m = sacks(ev)
    if m is None: continue
    if pl not in m: continue  # no defensive line: treat as did-not-record (Dabble void/zero rules vary) -> excluded
    rows.append(dict(x, hit=int(m[pl] < 0.5)))
def summ(rs):
    if not rs: return dict(n=0)
    n = len(rs); hit = sum(r['hit'] for r in rs) / n; nv = sum(r['dabble_novig_less'] for r in rs) / n; md = sum(r['model_less'] for r in rs) / n
    se = math.sqrt(max(hit * (1 - hit), 1e-6) / n)
    return dict(n=n, hit=hit, novig=nv, model=md, lb90_hit_minus_novig=hit - nv - 1.2816 * se,
                brier_model=sum((r['model_less'] - r['hit']) ** 2 for r in rs) / n, brier_novig=sum((r['dabble_novig_less'] - r['hit']) ** 2 for r in rs) / n)
out['P2_all'] = summ(rows); out['P2_gap5'] = summ([r for r in rows if r['gap_pp'] >= 5]); out['P2_n_frozen'] = len(seen)
json.dump(out, open(f'{H}/forward_grades.json', 'w'), indent=1, default=float)
print(json.dumps(out, default=float))
