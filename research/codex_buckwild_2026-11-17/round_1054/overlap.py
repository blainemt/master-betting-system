#!/usr/bin/env python3
"""Compare pregame schedule identities, never settlement or score data."""
import datetime as dt
import hashlib
import json
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
base = 'research/codex_buckwild_2026-11-17/'
p = base + 'round_793/cohort.json'
reference = 'abf1b53e3'

def git(spec):
    return subprocess.check_output(['git', 'show', spec], cwd=root)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def records(obj, start_key, expected):
    result = {}
    for row in obj['selected']:
        game = row['schedule_id']
        start = dt.datetime.fromisoformat(row[start_key].replace('Z', '+00:00'))
        if not isinstance(game, str) or not game.isdigit() or game in result or start.tzinfo is None or start.astimezone(ZoneInfo('America/New_York')).date().isoformat() != '2026-12-01':
            raise ValueError('invalid schedule identity, date or start')
        result[game] = start
    if len(result) != expected:
        raise ValueError('selected count mismatch')
    return result

commit = subprocess.check_output(['git', 'log', '--diff-filter=A', '--format=%H', reference, '--', p], cwd=root, text=True).splitlines()[-1]
raw793 = git(commit + ':' + p)
if raw793 != git(reference + ':' + p):
    raise ValueError('R793 cohort differs from creation')
a = json.loads(raw793)
r793 = git(commit + ':' + base + 'round_793/receipt.json.gz')
if a['errors'] or digest(r793) != a['receipt_sha256'] or a['target'] != '2026-12-01':
    raise ValueError('R793 receipt, target or errors')
folder = root / base / 'round_223'
raw223 = (folder / '2026-12-01.cohort.json').read_bytes()
b = json.loads(raw223)
r223 = (folder / '2026-12-01.receipt.json.gz').read_bytes()
if b['errors'] or digest(r223) != b['receipt_sha256'] or b['target_date'] != '2026-12-01' or b['pilot'] is not False or b['verdict'] != 'NEEDS_FORWARD_DATA':
    raise ValueError('R223 receipt, target or errors')
a_games = records(a, 'scheduled_start', a['counts']['selected_pairs'])
b_games = records(b, 'scheduled_start', b['counts']['selected_pairs'])
common = a_games.keys() & b_games.keys()
a_rows = {x['schedule_id']: x for x in a['selected']}
b_rows = {x['schedule_id']: x for x in b['selected']}
if any(not isinstance(r['first_half'].get('ticker'), str) or not r['first_half']['ticker'] for r in list(a_rows.values()) + list(b_rows.values())):
    raise ValueError('missing first-half ticker')
same_tickers = sum(a_rows[x]['first_half']['ticker'] == b_rows[x]['first_half']['ticker'] for x in common)
result = {'scope': 'R793 and R223 Dec 1 pregame selected schedule IDs and scheduled starts only',
          'reference': reference, 'r793_cohort_creation_commit': commit,
          'r793_cohort_sha256': digest(raw793), 'r793_receipt_sha256': digest(r793),
          'r223_cohort_sha256': digest(raw223), 'r223_receipt_sha256': digest(r223),
          'r793_games': len(a_games), 'r223_games': len(b_games),
          'shared_schedule_ids': len(common),
          'shared_start_discrepancies': sum(a_games[x] != b_games[x] for x in common),
          'shared_first_half_tickers': same_tickers,
          'outcomes_read': False,
          'limitations': ['No source response decompressed', 'IDs not independently authenticated as physical games', 'R223 capture chronology not independently authenticated', 'Overlap does not establish rule/side mapping, which outcomes were exposed, or actual execution', 'Other sealed cohorts and later changes not checked']}
Path(__file__).with_name('overlap.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))
