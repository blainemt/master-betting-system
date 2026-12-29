#!/usr/bin/env python3
"""Audit ID evidence at Q1 in round 125's historical replay; no live tickets."""
import collections, csv, datetime, gzip, json
from pathlib import Path
root = Path('research/model_continuous')
players = collections.defaultdict(set)
with gzip.open(root/'round_125/live_clock_rows.csv.gz', 'rt', newline='') as f:
    for r in csv.DictReader(f):
        players[r['gid']].add(r['pid'])
counts = collections.Counter()
for gid, ids in players.items():
    d = json.loads((Path('data/nba_factors/summary_slim')/f'{gid}.json').read_text())
    plays = d['plays']
    end = next(i for i,e in enumerate(plays) if e.get('p') == 1 and e.get('t') == 'End Period')
    prefix = {str(a) for e in plays[:end+1] for a in (e.get('ath') or [])}
    later = {str(a) for e in plays[end+1:] for a in (e.get('ath') or [])}
    counts['player_games'] += len(ids)
    counts['seen_by_q1_end'] += len(ids & prefix)
    counts['first_seen_later'] += len((ids-prefix) & later)
    counts['never_seen'] += len(ids-(prefix|later))
    # Independent per-player scan with an explicit event position.
    first = {}
    for i, e in enumerate(plays):
        for a in e.get('ath') or []:
            first.setdefault(str(a), i)
    for pid in ids:
        pos = first.get(pid)
        counts['check_seen_by_q1_end' if pos is not None and pos <= end else 'check_first_seen_later' if pos is not None else 'check_never_seen'] += 1
assert counts['player_games'] == counts['seen_by_q1_end'] + counts['first_seen_later'] + counts['never_seen']
for key in ('seen_by_q1_end','first_seen_later','never_seen'):
    assert counts[key] == counts['check_'+key]
result={'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(), 'games':len(players), 'counts':dict(counts), 'method':'All distinct player-game keys from round 125 replay; recorded athlete IDs in source event lists through the first Q1 End Period event, inclusive. IDs first seen in later events or never seen form the remaining groups. Set operations independently checked against per-player first event positions.', 'limitations':'An event-list athlete ID is not an on-court status, time played, injury status, verified event timestamp, or live quote. Replayed players already depend on final box participation and reconciliation; this is not an unbiased sample of players at Q1.'}
(root/'round_146/clock_prefix_audit.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
