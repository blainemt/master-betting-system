#!/usr/bin/env python3
"""Check only game status for priced frozen games whose recorded tips have passed."""
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parents[3]
freeze = root / 'research/model_continuous/freeze_2026-12-02/freeze.csv'
raw = freeze.read_bytes()
assert hashlib.sha256(raw).hexdigest() == '5c09f3b86d5469a071484c9ac8755d55dc57fd17bd91132fe48589e93141e1ce'
now = dt.datetime.now(dt.timezone.utc)
with freeze.open(newline='') as f:
    rows = [r for r in csv.DictReader(f) if r['status'] == 'INCLUDED']
priced = [r for r in rows if r['ask']]
due = [r for r in priced if dt.datetime.fromisoformat(r['tip_pt']) <= now]
statuses = []
for row in due:
    url = 'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event=' + row['game_id']
    req = Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urlopen(req, timeout=15) as response:
        data = json.load(response)
    typ = data['header']['competitions'][0]['status']['type']
    statuses.append({'game_id': row['game_id'], 'recorded_tip': row['tip_pt'], 'completed': typ['completed'], 'state': typ['state'], 'description': typ['description']})
result = {'checked_at_utc': now.isoformat(), 'freeze_sha256': hashlib.sha256(raw).hexdigest(), 'included': len(rows), 'priced': len(priced), 'priced_recorded_tip_reached': len(due), 'not_yet_due_priced': len(priced)-len(due), 'statuses': statuses}
Path(__file__).with_name('gate.json').write_text(json.dumps(result, indent=2)+'\n')
print(json.dumps(result, indent=2))
