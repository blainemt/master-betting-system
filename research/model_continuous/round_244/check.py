#!/usr/bin/env python3
"""Bounded freeze finality check; never reads ticket receipts or player outcomes."""
import collections
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
FREEZE = ROOT / 'research/model_continuous/freeze_2026-12-01'
out = ROOT / 'research/model_continuous/round_244/check.json'
now = dt.datetime.now(dt.timezone.utc)
rows = list(csv.DictReader((FREEZE / 'freeze.csv').open(newline='')))
included = [r for r in rows if r['status'] == 'INCLUDED']
due = [r for r in included if dt.datetime.fromisoformat(r['tip_pt']) <= now]
status = []
for row in due:
    if row['sport'] != 'NCAAB':
        status.append({'game_id': row['game_id'], 'status': 'not_checked_sport'})
        continue
    url = ('https://site.api.espn.com/apis/site/v2/sports/basketball/'
           'mens-college-basketball/summary?event=' + row['game_id'])
    try:
        with urllib.request.urlopen(url, timeout=12) as response:
            obj = json.load(response)
        comp = obj['header']['competitions'][0]
        typ = comp['status']['type']
        status.append({'game_id': row['game_id'], 'scheduled_tip_pt': row['tip_pt'],
                       'espn_date': comp.get('date'), 'state': typ.get('state'),
                       'completed': typ.get('completed'), 'detail': typ.get('detail'),
                       'source': url})
    except (OSError, KeyError, IndexError, ValueError) as exc:
        status.append({'game_id': row['game_id'], 'status': 'unverified',
                       'error': type(exc).__name__})
seal = {}
for line in (FREEZE / 'FREEZE.sha256').read_text().splitlines():
    digest, name = line.split(maxsplit=1)
    seal[name] = {'expected': digest, 'actual': hashlib.sha256((ROOT / name).read_bytes()).hexdigest()}
commit = subprocess.check_output(['git', 'log', '-1', '--format=%H %cI', '--',
                                  str((FREEZE / 'FREEZE.md').relative_to(ROOT))], cwd=ROOT, text=True).strip()
result = {'checked_at_utc': now.isoformat(), 'freeze_commit': commit,
          'seal': seal, 'status_counts': dict(collections.Counter(r['status'] for r in rows)),
          'included_by_sport': dict(collections.Counter(r['sport'] for r in included)),
          'included_with_model_and_ask': sum(bool(r['model_p']) and bool(r['ask']) for r in included),
          'first_included_scheduled_tip_pt': min(r['tip_pt'] for r in included),
          'included_scheduled_by_check': len(due), 'due_game_status': status}
out.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
