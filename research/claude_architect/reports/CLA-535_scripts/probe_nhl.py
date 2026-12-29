"""Probe ESPN NHL grading files: date coverage and shot-play fields. Read-only."""
import json, glob, collections

fs = sorted(glob.glob('/workspace/master-betting/data/raw/grading/espn_nhl_*.json'))
print(len(fs))
dates = collections.Counter()
for f in fs:
    try:
        d = json.load(open(f))
    except Exception:
        print('bad', f)
        continue
    dates[d['header']['competitions'][0]['date'][:10]] += 1
items = sorted(dates.items())
print(items[:3], items[-8:], len(items))
d = json.load(open(fs[0]))
shown = collections.Counter()
for p in d['plays']:
    t = p['type']['text']
    if t in ('Shot', 'Takeaway', 'Giveaway', 'Goal', 'Missed', 'Blocked') and shown[t] < 2:
        shown[t] += 1
        keep = {k: p.get(k) for k in ('type', 'text', 'clock', 'team', 'participants', 'coordinate', 'period')}
        print(json.dumps(keep)[:700])
for c in d['header']['competitions'][0]['competitors']:
    print(c['team']['id'], c['team'].get('abbreviation'), c['homeAway'])
print(json.dumps(d.get('pickcenter', [])[:1])[:400])
