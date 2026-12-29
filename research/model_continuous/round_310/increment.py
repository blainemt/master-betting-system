from pathlib import Path
import collections, gzip, json
D=Path('research/model_continuous/round_310')
P=Path('research/model_continuous/round_284')
def read(path):
    with gzip.open(path,'rt') as f:
        return [json.loads(line) for line in f if line.strip()]
old=read(P/'grades.jsonl.gz'); new=read(D/'grades.jsonl.gz'); forecasts=read(D/'forecasts.jsonl.gz')
o={r['ticker']:r for r in old}; n={r['ticker']:r for r in new}; f={r['ticker']:r for r in forecasts}
assert len(o)==len(old) and len(n)==len(new) and len(f)==len(forecasts)
assert all(k in n and n[k]==v for k,v in o.items())
extra=[n[k] for k in n.keys()-o.keys()]
assert all(r['ticker'] in f for r in extra)
sides=collections.Counter()
for r in extra:
    for side in ('yes','no'):
        p=f[r['ticker']].get(side+'_model_p')
        sides['missing_model_p' if p is None else 'model_present']+=1
out={'previous_tickers':len(old),'new_tickers':len(extra),'games':len({r['event_id'] for r in extra}),'new_sides':2*len(extra),'sides_by_probability_availability':dict(sides),'old_grades_changed':0,'old_grades_missing':0}
(D/'increment_verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
