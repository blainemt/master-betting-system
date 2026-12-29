#!/usr/bin/env python3
"""Score only newly final priced games named in the gate receipt; save raw evidence."""
import csv, datetime as dt, gzip, hashlib, importlib.util, json, math, sys
from pathlib import Path
root = Path(__file__).resolve().parents[3]
out = Path(__file__).resolve().parent
freeze = root / 'research/model_continuous/freeze_2026-12-02/freeze.csv'
assert hashlib.sha256(freeze.read_bytes()).hexdigest() == '5c09f3b86d5469a071484c9ac8755d55dc57fd17bd91132fe48589e93141e1ce'
assert hashlib.sha256((freeze.parent/'FREEZE.md').read_bytes()).hexdigest() == 'edbcad8fe7b51ef17004d02b677a3b13e51dd90b15bd19b8ba1086a838bda177'
gate = json.loads((out/'gate.json').read_text())
assert gate['freeze_sha256'] == hashlib.sha256(freeze.read_bytes()).hexdigest()
now = dt.datetime.now(dt.timezone.utc)
assert now >= dt.datetime.fromisoformat('2026-12-02T19:30:22+00:00'), 'scoring poll is too early'
assert now - dt.datetime.fromisoformat(gate['checked_at_utc']) < dt.timedelta(minutes=10)
sys.path.insert(0, str(root/'research/model_continuous/round_376'))
from select_new_finals import select_new_finals
with gzip.open(root/'research/model_continuous/round_372/delta.json.gz', 'rt') as f:
    prior = {r['game_id'] for r in json.load(f)['scores']}
with freeze.open(newline='') as f:
    priced_ids = [r['game_id'] for r in csv.DictReader(f) if r['status'] == 'INCLUDED' and r['ask']]
final_ids = set(select_new_finals(priced_ids, gate['statuses'], prior))
assert final_ids, 'CURRENT 16: no newly final priced game'
all_rows = list(csv.DictReader(freeze.open(newline='')))
rows = {r['game_id']: r for r in all_rows}
assert len(rows) == len(all_rows), 'duplicate frozen game IDs'
spec = importlib.util.spec_from_file_location('grader',root/'research/model_continuous/cbb_identity_grader.py')
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
spec = importlib.util.spec_from_file_location('paper_batch',root/'research/model_continuous/round_371/paper_batch.py')
batch = importlib.util.module_from_spec(spec); spec.loader.exec_module(batch)
checks=[]; scores=[]; receipts={}
for game_id in sorted(final_ids):
    row=rows[game_id]
    assert row['status']=='INCLUDED' and row['ask'] and row['ticker']
    try:
        summary=g.get('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event='+game_id)
        if not summary['header']['competitions'][0]['status']['type'].get('completed'):
            checks.append({'game_id':game_id,'reason':'not_final'}); continue
        market=g.get('https://api.elections.kalshi.com/trade-api/v2/markets/'+row['ticker']).get('market')
        receipts[game_id]={'summary':summary,'market':market}
        decision = batch.grade_batch([{'row':row,'summary':summary,'market':market}])
        reason = decision['decisions'][0]['reason']
        score = decision['scores'][0] if decision['scores'] else None
        checks.append({'game_id':game_id,'reason':reason})
        if score: scores.append(score)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        checks.append({'game_id':game_id,'reason':'fetch_or_parse_failed','error':type(e).__name__})
obj={'checked_at_utc':now.isoformat(),'freeze_sha256':hashlib.sha256(freeze.read_bytes()).hexdigest(),'gate_checked_at_utc':gate['checked_at_utc'],'checks':checks,'scores':scores,'receipts':receipts,'metrics':g.metrics(scores)}
with (out/'delta.json.gz').open('xb') as raw:
    with gzip.GzipFile(fileobj=raw,mode='wb',mtime=0) as f: f.write((json.dumps(obj,separators=(',',':'),allow_nan=False)+'\n').encode())
print(json.dumps({k:obj[k] for k in ('checked_at_utc','checks','scores','metrics')},indent=2))
