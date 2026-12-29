#!/usr/bin/env python3
"""Check status only for newly due priced games in the sealed paper freeze."""
import csv, datetime as dt, gzip, hashlib, json
from pathlib import Path
from urllib.request import Request, urlopen
root = Path(__file__).resolve().parents[3]
base = root / 'research/model_continuous'
freeze = base / 'freeze_2026-12-02/freeze.csv'
protocol = freeze.parent / 'FREEZE.md'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(freeze) == '5c09f3b86d5469a071484c9ac8755d55dc57fd17bd91132fe48589e93141e1ce'
assert sha(protocol) == 'edbcad8fe7b51ef17004d02b677a3b13e51dd90b15bd19b8ba1086a838bda177'
with gzip.open(base/'round_372/delta.json.gz', 'rt') as f:
    prior = {r['game_id'] for r in json.load(f)['scores']}
with gzip.open(base/'round_425/delta.json.gz', 'rt') as f:
    prior.update(r['game_id'] for r in json.load(f)['scores'])
prior.update(r['game_id'] for r in json.loads((base/'round_426/verified_delta.json').read_text())['scores'])
assert prior == {'401912233', '401920359', '401920748', '401920907'}
excluded = {'401918989', '401909518', '401925842', '401919202', '401921268', '401921877', '401926146', '401911036', '401911037', '401919203', '401920078', '401922233'} # prior failed guards
now = dt.datetime.now(dt.timezone.utc)
assert now >= dt.datetime.fromisoformat('2026-12-03T02:38:00+00:00')
with freeze.open(newline='') as f:
    rows = [r for r in csv.DictReader(f) if r['status'] == 'INCLUDED']
priced = [r for r in rows if r['ask']]
due = [r for r in priced if dt.datetime.fromisoformat(r['tip_pt']) <= now]
targets = [r for r in due if r['game_id'] not in prior | excluded]
statuses = []
for row in targets:
    url = 'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event=' + row['game_id']
    try:
        with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=15) as response:
            data = json.load(response)
        typ = data['header']['competitions'][0]['status']['type']
        statuses.append({'game_id':row['game_id'], 'recorded_tip':row['tip_pt'], 'completed':typ['completed'], 'state':typ['state'], 'description':typ['description']})
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        statuses.append({'game_id':row['game_id'], 'error':type(e).__name__})
result = {'checked_at_utc':now.isoformat(), 'freeze_sha256':sha(freeze), 'protocol_sha256':sha(protocol), 'included':len(rows), 'priced':len(priced), 'priced_tips_reached':len(due), 'prior_scored_ids':sorted(prior), 'prior_guard_excluded_ids':sorted(excluded), 'status_checked':statuses, 'new_final_ids':[s['game_id'] for s in statuses if s.get('completed') is True]}
Path(__file__).with_name('gate.json').write_text(json.dumps(result, indent=2)+'\n')
print(json.dumps(result, indent=2))
