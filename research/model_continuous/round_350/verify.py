#!/usr/bin/env python3
"""Independent reconstruction from named summary files and the source cohort."""
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
source = ROOT/'research/model_continuous/round_168/cohort.csv'
expected = json.loads((OUT/'results.json').read_text())
assert hashlib.sha256(source.read_bytes()).hexdigest() == expected['source_sha256']
excluded = set()
for name, sha in expected['exclusion_hashes'].items():
    path = ROOT/name
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sha
    with path.open(newline='') as f:
        excluded.update(r['game_id'] for r in csv.DictReader(f))
valid = []
with source.open(newline='') as f:
    for row in csv.DictReader(f):
        path = ROOT/'data/cbb/summaries'/f"{row['game_id']}.json"
        if not path.exists():
            continue
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected['summary_hashes'][row['game_id']]
        try:
            data = json.loads(raw)
            if str(data['header']['id']) != row['game_id']:
                continue
            crew = data['gameInfo']['officials']
            if not isinstance(crew, list) or len(crew) != 3:
                continue
            crew = [' '.join(o['fullName'].casefold().split()) for o in crew]
            if len(set(crew)) != 3 or any(not o for o in crew):
                continue
            mid, ask, y = float(row['mid']), float(row['yes_ask']), int(row['y'])
            if not (0 < mid < 1 and 0 < ask < 1 and y in (0, 1)):
                continue
            valid.append((row, crew, mid, ask, y))
        except (KeyError, ValueError, TypeError, json.JSONDecodeError):
            continue

saved = {r['game_id']: r for r in map(json.loads, (OUT/'rows.jsonl').read_text().splitlines())}
assert len(saved) == expected['counts']['scored'] == expected['games']
reconstructed = {}
target_support = []
for row, crew, mid, ask, y in valid:
    if not '2026-11-21' <= row['date_pt'] <= '2026-11-28':
        continue
    if row['game_id'] in excluded:
        continue
    histories = [[(old['game_id'], old['date_pt'], oldy-oldmid)
                  for old, oldcrew, oldmid, _, oldy in valid
                  if old['date_pt'] < row['date_pt'] and name in oldcrew]
                 for name in crew]
    target_support.append({'game_id':row['game_id'], 'date_pt':row['date_pt'],
                           'prior_counts':[len(h) for h in histories],
                           'eligible':all(len(h) >= 5 for h in histories)})
    if any(len(h) < 5 for h in histories):
        continue
    x = sum(sum(t[2] for t in h)/(10+len(h)) for h in histories)/3
    z = math.log(mid/(1-mid))
    p = 1/(1+math.exp(-z-.5*x))
    m = 1/(1+math.exp(-z+.5*x))
    s = saved[row['game_id']]
    assert s['officials'] == crew and s['y'] == y
    assert abs(s['x']-x)<1e-12 and abs(s['plus']-p)<1e-12 and abs(s['minus']-m)<1e-12
    for records, history in zip(s['prior'], histories):
        assert {(r['game_id'],r['date']) for r in records} == {(h[0],h[1]) for h in history}
    reconstructed[row['game_id']] = (y, mid, ask, p, m)
assert set(reconstructed) == set(saved)
assert sum(v[0] for v in reconstructed.values()) == expected['hits']
if reconstructed:
    for key, ix in [('mid',1),('yes_ask',2),('plus',3),('minus',4)]:
        values=list(reconstructed.values()); n=len(values)
        b=sum((v[ix]-v[0])**2 for v in values)/n
        ll=sum(-(v[0]*math.log(max(.001,min(.999,v[ix])))+(1-v[0])*math.log1p(-max(.001,min(.999,v[ix])))) for v in values)/n
        assert abs(b-expected['metrics'][key]['brier'])<1e-12
        assert abs(ll-expected['metrics'][key]['logloss'])<1e-12
        assert abs(sum(v[ix] for v in values)/n-expected['metrics'][key]['mean'])<1e-12
else:
    assert expected['metrics'] == {}
result={'verified_rows':len(reconstructed),'verified_summary_hashes':len(expected['summary_hashes']),
        'valid_crew_games':len(valid),'hits':sum(v[0] for v in reconstructed.values()),
        'scored_dates':len({r['date_pt'] for r in saved.values()}),
        'target_support':target_support,
        'note':'Reconstructs saved joins and arithmetic, not historical assignment/quote custody.'}
(OUT/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
