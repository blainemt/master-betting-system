"""Probe ESPN NFL summary structure (one pre-Dec 27 file). Read-only."""
import json, collections, glob
fs = sorted(glob.glob('/workspace/master-betting/data/raw/grading/espn_nfl_*.json'))
d = json.load(open(fs[0]))
c = d['header']['competitions'][0]
print(c['date'], d['header'].get('week'), [x['team']['abbreviation'] for x in c['competitors']])
dr = d['drives']['previous']
print(len(dr), list(dr[0].keys()))
print({k: dr[0].get(k) for k in ('description', 'result', 'timeElapsed', 'offensivePlays', 'yards', 'start')})
ty = collections.Counter()
nh = 0
for x in dr:
    for p in x.get('plays', []):
        ty[p['type']['text']] += 1
        nh += 'No Huddle' in p.get('text', '')
print(ty.most_common(30), 'nohuddle', nh)
p = dr[1]['plays'][1]
print(json.dumps({k: p.get(k) for k in ('type', 'text', 'period', 'clock', 'start', 'statYardage', 'awayScore', 'homeScore', 'scoringPlay')})[:900])
