#!/usr/bin/env python3
"""Compare only frozen pregame IDs and start times; never read outcomes."""
import datetime as dt
import hashlib
import json
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
BASE = 'research/codex_buckwild_2026-11-17/'
REF = '2659b6022'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(path):
    return subprocess.check_output(['git', 'show', f'{REF}:{BASE}{path}'], cwd=ROOT)


def games(obj, expected):
    out = {}
    for row in obj['selected']:
        gid = row['schedule_id']
        start = dt.datetime.fromisoformat(row['scheduled_start'].replace('Z', '+00:00'))
        if not isinstance(gid, str) or not gid.isdigit() or gid in out:
            raise ValueError('bad or duplicate schedule identity')
        if start.tzinfo is None or start.astimezone(ZoneInfo('America/New_York')).date().isoformat() != '2026-12-01':
            raise ValueError('bad start or slate date')
        out[gid] = start
    if len(out) != expected:
        raise ValueError('count mismatch')
    return out


a_raw = git_blob('round_795/cohort.json')
a = json.loads(a_raw)
a_receipt = git_blob('round_795/receipt.json.gz')
b_dir = ROOT / BASE / 'round_223'
b_raw = (b_dir / '2026-12-01.cohort.json').read_bytes()
b = json.loads(b_raw)
b_receipt = (b_dir / '2026-12-01.receipt.json.gz').read_bytes()
if a['target'] != '2026-12-01' or a['errors'] or sha(a_receipt) != a['receipt_sha256']:
    raise ValueError('R795 cohort/receipt error')
if b['target_date'] != '2026-12-01' or b['errors'] or b['pilot'] is not False or sha(b_receipt) != b['receipt_sha256']:
    raise ValueError('R223 cohort/receipt error')
aa = games(a, a['counts']['selected_games'])
bb = games(b, b['counts']['selected_pairs'])
common = aa.keys() & bb.keys()
result = {
    'scope': 'R795 total ladder and R223 half/full Dec 1 schedule IDs and starts only',
    'r795_reference': REF,
    'r795_cohort_sha256': sha(a_raw), 'r795_receipt_sha256': sha(a_receipt),
    'r223_cohort_sha256': sha(b_raw), 'r223_receipt_sha256': sha(b_receipt),
    'r795_games': len(aa), 'r223_games': len(bb), 'shared_schedule_ids': len(common),
    'shared_start_disagreements': sum(aa[k] != bb[k] for k in common),
    'outcomes_read': False,
    'limitations': ['IDs and clocks not independently authenticated', 'No receipts decompressed', 'Different market types; shared game does not prove shared contract or outcome disclosure', 'Other protected cohorts, venue rules and execution not checked']
}
Path(__file__).with_name('overlap.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))
