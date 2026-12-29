#!/usr/bin/env python3
"""Compare only pregame R817/R223 game identities, starts and winner tickers."""
import datetime as dt
import hashlib
import json
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
base = 'research/codex_buckwild_2026-11-17/'
path = base + 'round_817/capture.json'

def git(spec):
    return subprocess.check_output(['git', 'show', spec], cwd=root)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def instant(value):
    x = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if x.tzinfo is None:
        raise ValueError('naive timestamp')
    return x

def main():
    commits = subprocess.check_output(['git', 'log', '--all', '--diff-filter=A', '--format=%H', '--', path], cwd=root, text=True).splitlines()
    commit = commits[-1]
    raw = git(commit + ':' + path)
    if raw != git('699ed7d28:' + path):
        raise ValueError('capture differs from reported snapshot')
    a = json.loads(raw)
    receipt = git(commit + ':' + base + 'round_817/receipt.json.gz')
    if sha(receipt) != a['receipt_sha256'] or a['errors'] or a['date'] != '2026-12-01':
        raise ValueError('R817 receipt/date/errors')
    target = dt.date(2026, 12, 1)
    et = ZoneInfo('America/New_York')
    left = {}
    for row in a['selected']:
        gid = str(row['game_id'])
        start = instant(row['start'])
        if not gid.isdigit() or gid in left or start.astimezone(et).date() != target:
            raise ValueError('R817 duplicate, date or ID')
        left[gid] = (start, row['winner_ticker'])
    if len(left) != a['counts']['selected_games']:
        raise ValueError('R817 selected count')
    d = root / base / 'round_223'
    braw = (d / '2026-12-01.cohort.json').read_bytes()
    b = json.loads(braw)
    br = (d / '2026-12-01.receipt.json.gz').read_bytes()
    if sha(br) != b['receipt_sha256'] or b['target_date'] != str(target) or b['pilot'] is not False or b['errors'] or b['verdict'] != 'NEEDS_FORWARD_DATA':
        raise ValueError('R223 receipt/date/errors')
    right = {}
    for row in b['selected']:
        gid = str(row['schedule_id'])
        start = instant(row['scheduled_start'])
        if not gid.isdigit() or gid in right or start.astimezone(et).date() != target:
            raise ValueError('R223 duplicate, date or ID')
        right[gid] = (start, row['full_game']['ticker'])
    if len(right) != b['counts']['selected_pairs']:
        raise ValueError('R223 selected count')
    common = set(left) & set(right)
    result = {'scope': 'Dec 1 R817 and R223 pregame frozen IDs, starts and full-game winner tickers only',
        'r817_creation_commit': commit, 'r817_capture_sha256': sha(raw), 'r817_receipt_sha256': sha(receipt),
        'r223_capture_sha256': sha(braw), 'r223_receipt_sha256': sha(br),
        'r817_games': len(left), 'r223_games': len(right), 'shared_game_ids': len(common),
        'shared_start_disagreements': sum(left[g][0] != right[g][0] for g in common),
        'shared_winner_tickers': sum(left[g][1] == right[g][1] for g in common),
        'outcomes_accessed': False,
        'limitations': ['ID equality does not independently authenticate physical identity', 'hashes do not independently verify capture chronology', 'different tickers do not establish disjoint outcomes', 'other cohort seals, terms and finality not established']}
    Path(__file__).with_name('overlap.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == '__main__':
    main()
