"""Diagnostic for S1: distribution of time gap and previous-event zone before NHL unblocked attempts (pre-Dec 27 games)."""
import json, glob, collections, sys
sys.path.insert(0, '/workspace/master-betting/research/claude_architect/reports/CLA-535_scripts')
from s1_nhl_extract import secs, pt_date, ATT, SHOTLIKE
import statistics

dtc = collections.Counter(); prevty = collections.Counter(); zone = collections.Counter(); order_bad = 0; n = 0
for f in sorted(glob.glob('/workspace/master-betting/data/raw/grading/espn_nhl_*.json'))[:120]:
    d = json.load(open(f))
    if pt_date(d['header']['competitions'][0]['date']) >= '2026-12-27':
        continue
    pl = []
    for p in d['plays']:
        t = secs(p.get('clock', {}).get('displayValue', ''))
        per = p.get('period', {}).get('number')
        if t is None or per is None:
            continue
        co = p.get('coordinate') or {}
        pl.append((per, t, p['type']['id'], p['type']['text'], (p.get('team') or {}).get('id'), co.get('x')))
    for i in range(1, len(pl)):
        if pl[i][0] == pl[i - 1][0] and pl[i][1] < pl[i - 1][1]:
            order_bad += 1
    tids = set(x[4] for x in pl if x[2] in ATT)
    dirs = {}
    for per in set(x[0] for x in pl):
        for tid in tids:
            xs = [x[5] for x in pl if x[0] == per and x[4] == tid and x[2] in ATT and x[5] is not None and abs(x[5]) > 25]
            if len(xs) >= 2:
                dirs[(per, tid)] = 1 if statistics.median(xs) > 0 else -1
    for i, x in enumerate(pl):
        if x[2] not in ATT or i == 0:
            continue
        q = pl[i - 1]
        if q[0] != x[0]:
            continue
        n += 1
        dt = x[1] - q[1]
        dtc[min(dt, 20)] += 1
        if dt <= 4:
            prevty[q[3]] += 1
            dr = dirs.get((x[0], x[4]))
            if dr and q[5] is not None:
                xr = q[5] * dr
                zone['O' if xr >= 25 else ('N' if xr > -25 else 'D')] += 1
print('attempts', n, 'order inversions', order_bad)
print('dt', sorted(dtc.items()))
print('prev type (dt<=4)', prevty.most_common(15))
print('prev zone (dt<=4)', zone)
