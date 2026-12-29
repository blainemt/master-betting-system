#!/usr/bin/env python3
"""Compare pregame identities only; never access outcome sources."""
import hashlib
import json
from pathlib import Path

base = Path(__file__).resolve().parent.parent
out = Path(__file__).resolve().parent
p249 = base / 'round_249' / 'freeze_summary.json'
p251 = base / 'round_251' / 'forward_receipt_summary.json'
a, b = (json.loads(p.read_text()) for p in (p249, p251))
rows = a['cohort']
index = {}
for r in rows:
    key = (str(r['game']), r['side'])
    index.setdefault(key, []).append(r['ticker'])
pairs = b['pairs']
issues = []
all_games = []
checked = 0
for pair in pairs:
    games = [str(g) for g in pair['games']]
    all_games.extend(games)
    for side in ('home', 'away'):
        tickers = pair['sides'][side]['tickers']
        if len(games) != len(tickers):
            issues.append('pair length mismatch')
            continue
        for game, ticker in zip(games, tickers):
            checked += 1
            if index.get((game, side)) != [ticker]:
                issues.append(f'identity mismatch: {game}/{side}')
if len(set(all_games)) != len(all_games):
    issues.append('repeated game in R251 pairs')
cohort_games = {str(r['game']) for r in rows}
overlap = set(all_games) & cohort_games
result = {
    'inputs_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (p249,p251)},
    'r249_sides': len(rows), 'r249_unique_games': len(cohort_games),
    'r251_pairs': len(pairs), 'r251_pair_games': len(set(all_games)),
    'overlapping_games': len(overlap), 'pair_side_identities_checked': checked,
    'issues': issues, 'result': 'OVERLAP_CONFIRMED' if overlap and not issues else 'REVIEW_REQUIRED',
    'scope': 'pregame summaries only; no result, execution, or completeness assertion'
}
(out / 'overlap.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
