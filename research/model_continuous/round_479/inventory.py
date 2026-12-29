#!/usr/bin/env python3
"""Inventory ticker identities and forecast metadata; never inspect grade results."""
import collections, gzip, hashlib, json
from pathlib import Path
root = Path('research/model_continuous')
source = Path('research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6')
def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''): h.update(block)
    return h.hexdigest()
def tickers(stream):
    return collections.Counter(json.loads(line)['ticker'] for line in stream if line.strip())
grade, forecast = source/'grades.jsonl', source/'forecasts.jsonl'
before = {p.name:sha(p) for p in (grade,forecast)}
with gzip.open(root/'round_478/grades.jsonl.gz','rt') as f: old=tickers(f)
with grade.open() as f: current=tickers(f)
assert all(v==1 for v in old.values()) and all(v==1 for v in current.values())
new=set(current)-set(old); metadata=collections.Counter()
with forecast.open() as f:
    for line in f:
        x=json.loads(line)
        if x['ticker'] in new:
            metadata[(x.get('game_date_pt'), x.get('event_id'), x.get('series'))]+=1
assert before=={p.name:sha(p) for p in (grade,forecast)}
result={'source_sha256':before, 'prior_snapshot_sha256':sha(root/'round_478/grades.jsonl.gz'),
        'prior_tickers':len(old), 'current_tickers':len(current), 'missing_prior_tickers':len(set(old)-set(current)),
        'new_tickers':len(new), 'new_forecasts_by_date_event_series':[
            {'date':date,'event_id':event,'series':series,'tickers':n}
            for (date,event,series),n in sorted(metadata.items())]}
assert sum(metadata.values())==len(new)
(root/'round_479/inventory.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
