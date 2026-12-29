#!/usr/bin/env python3
"""Compare only pregame schedule identities and starts; no outcomes or receipt contents."""
import datetime as dt
import hashlib
import json
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
BASE = 'research/codex_buckwild_2026-11-17/'
REF = 'e06d476d2'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def blob(path):
    return subprocess.check_output(['git', 'show', f'{REF}:{BASE}{path}'], cwd=ROOT)

def games(obj, expected):
    output = {}
    for row in obj['selected']:
        gid = row['schedule_id']
        start = dt.datetime.fromisoformat(row['scheduled_start'].replace('Z', '+00:00'))
        if not isinstance(gid, str) or not gid.isdigit() or gid in output:
            raise ValueError('invalid, missing, or duplicate schedule ID')
        if start.tzinfo is None or start.astimezone(ZoneInfo('America/New_York')).date().isoformat() != '2026-12-01':
            raise ValueError('invalid start or slate date')
        output[gid] = start
    if len(output) != expected:
        raise ValueError('selected count mismatch')
    return output

a_raw = blob('round_796/cohort.json')
a = json.loads(a_raw)
a_receipt = blob('round_796/receipt.json.gz')
b_dir = ROOT / BASE / 'round_223'
b_raw = (b_dir / '2026-12-01.cohort.json').read_bytes()
b = json.loads(b_raw)
b_receipt = (b_dir / '2026-12-01.receipt.json.gz').read_bytes()
if a['target'] != '2026-12-01' or a['errors'] or sha(a_receipt) != a['receipt_sha256']:
    raise ValueError('R796 cohort/receipt mismatch')
if b['target_date'] != '2026-12-01' or b['errors'] or b['pilot'] is not False or sha(b_receipt) != b['receipt_sha256']:
    raise ValueError('R223 cohort/receipt mismatch')
aa = games(a, a['counts']['selected_games'])
bb = games(b, b['counts']['selected_pairs'])
common = aa.keys() & bb.keys()
result = {
    'scope': 'R796 first-half totals and R223 half/full winner Dec 1 pregame schedule IDs and starts',
    'r796_reference': REF,
    'r796_cohort_sha256': sha(a_raw), 'r796_receipt_sha256': sha(a_receipt),
    'r223_cohort_sha256': sha(b_raw), 'r223_receipt_sha256': sha(b_receipt),
    'r796_games': len(aa), 'r223_games': len(bb), 'shared_schedule_ids': len(common),
    'shared_start_disagreements': sum(aa[k] != bb[k] for k in common),
    'outcomes_read': False,
    'limitations': ['IDs and clocks not independently authenticated', 'Receipt hashes checked without decompression', 'Different market types; shared games do not establish identical contracts or disclosed outcomes', 'Other protected cohorts, venue rules and execution not checked']
}
Path(__file__).with_name('overlap.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))
