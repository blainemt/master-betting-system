#!/usr/bin/env python3
"""Compare frozen pregame IDs only; output aggregates, never read outcome sources."""
import datetime as dt
import hashlib
import json
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
BASE = 'research/codex_buckwild_2026-11-17/'
R790 = BASE + 'round_790/'
R223 = ROOT / BASE / 'round_223'
sha = lambda b: hashlib.sha256(b).hexdigest()

def git_bytes(spec):
    return subprocess.check_output(['git', 'show', spec], cwd=ROOT)

def instant(value):
    parsed = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('naive time')
    return parsed

def main():
    # Retrieve original pregame freeze and its receipt from Git, never current
    # outcome data. Compare to original creation commit, not merely HEAD.
    p = R790 + 'cohort.json'
    commit = subprocess.check_output(['git', 'log', '--diff-filter=A', '--format=%H', '--', p], cwd=ROOT, text=True).splitlines()[-1]
    raw = git_bytes(commit + ':' + p)
    if raw != git_bytes('HEAD:' + p):
        raise ValueError('R790 cohort changed since original commit')
    a = json.loads(raw)
    receipt = git_bytes(commit + ':' + R790 + 'receipt.json.gz')
    if sha(receipt) != a['receipt_sha256'] or a['errors']:
        raise ValueError('R790 receipt or errors')
    et = ZoneInfo('America/New_York')
    target = dt.date(2026, 12, 1)
    ma = {}
    for row in a['selected']:
        gid, start = row['schedule_id'], instant(row['start'])
        if not isinstance(gid, str) or not gid.isdigit() or gid in ma or start.astimezone(et).date() != target:
            raise ValueError('R790 duplicate/date/identity')
        ma[gid] = start
    if len(ma) != a['counts']['selected_games']:
        raise ValueError('R790 count mismatch')
    braw = (R223 / '2026-12-01.cohort.json').read_bytes()
    b = json.loads(braw)
    breceipt = (R223 / '2026-12-01.receipt.json.gz').read_bytes()
    if sha(breceipt) != b['receipt_sha256'] or b['target_date'] != str(target) or b['pilot'] is not False or b['errors'] or b['verdict'] != 'NEEDS_FORWARD_DATA':
        raise ValueError('R223 receipt or metadata')
    mb = {}
    for row in b['selected']:
        gid, start = row['schedule_id'], instant(row['scheduled_start'])
        if not isinstance(gid, str) or not gid.isdigit() or gid in mb or start.astimezone(et).date() != target:
            raise ValueError('R223 duplicate/date/identity')
        mb[gid] = start
    if len(mb) != b['counts']['selected_pairs']:
        raise ValueError('R223 count mismatch')
    common = set(ma) & set(mb)
    result = {
        'scope': 'R790 Dec 1 frozen games vs R223 Dec 1 frozen games; pregame IDs and scheduled starts only',
        'r790_creation_commit': commit,
        'r790_cohort_sha256': sha(raw), 'r790_receipt_sha256': sha(receipt),
        'r223_cohort_sha256': sha(braw), 'r223_receipt_sha256': sha(breceipt),
        'r790_selected_games': len(ma), 'r223_selected_games': len(mb),
        'shared_games': len(common), 'shared_start_discrepancies': sum(ma[x] != mb[x] for x in common),
        'outcomes_read': False,
        'limitations': ['ID equality is not independently authenticated physical-game identity', 'R223 files and their locally named hash do not independently authenticate capture chronology', 'matching games do not establish which side, rules, results or actual execution', 'other sealed cohorts and later schedule changes not ruled out'],
    }
    Path(__file__).with_name('overlap.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == '__main__':
    main()
