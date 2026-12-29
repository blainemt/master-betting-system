#!/usr/bin/env python3
import collections, gzip, json
from pathlib import Path
root = Path('research/model_continuous')
def read(round_no, name):
    with gzip.open(root / f'round_{round_no}' / f'{name}.jsonl.gz', 'rt') as f:
        return [json.loads(line) for line in f if line.strip()]
old, current, forecasts = read(280, 'grades'), read(281, 'grades'), read(281, 'forecasts')
oldmap = {x['ticker']:x for x in old}
newmap = {x['ticker']:x for x in current}
fm = {x['ticker']:x for x in forecasts}
assert len(oldmap) == len(old) and len(newmap) == len(current)
assert oldmap.keys() <= newmap.keys()
new = [x for key,x in newmap.items() if key not in oldmap]
assert all(x['ticker'] in fm for x in new)
missing = collections.Counter()
games = collections.Counter()
for item in new:
    f = fm[item['ticker']]
    games[(f['event_id'],f['series'])] += 1
    for side in ('yes','no'):
        p = f.get(side + '_model_p')
        ask = f.get(side + '_ask')
        missing[(p is None, ask is None)] += 1
result = {'new_tickers':len(new), 'new_sides_missing_model_p':sum(v for (mp,_),v in missing.items() if mp),
          'new_sides_total':2*len(new), 'new_sides_missing_model_p_and_ask':missing[(True,True)],
          'groups':[{'event_id':e,'series':s,'tickers':n} for (e,s),n in sorted(games.items())]}
assert result['new_tickers']==25 and result['new_sides_missing_model_p']==50
(root/'round_281'/'new_grade_verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
