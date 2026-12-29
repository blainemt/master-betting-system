#!/usr/bin/env python3
"""Compare only pregame IDs in R279's frozen cohort and R191's first forward capture."""
import gzip
import hashlib
import json
import pathlib
import subprocess

root = pathlib.Path(__file__).resolve().parent.parent
blob = subprocess.check_output(['git', 'show', 'HEAD:research/codex_buckwild_2026-11-17/round_279/cohort.json.gz'])
r279 = json.loads(gzip.decompress(blob))
r191_path = root / 'round_191/forward_2026-11-25_results.json'
r191 = json.loads(r191_path.read_bytes())
assert r279['schema'] == 'r279_forward_capture_v1'
assert r191['protocol'] == 'R191-NHL-MULTISLATE' and r191['day'] == '2026-11-25'
assert r191['cohort'] is True and r191['settlement_read'] is False
receipt_path = root / 'round_191/forward_2026-11-25_receipts.json.gz'
assert hashlib.sha256(receipt_path.read_bytes()).hexdigest() == r191['receipt_sha256']
assert hashlib.sha256(blob).hexdigest() == '75bba28515fc8b16084a77bad26e4dd117db62805736db8f0c4ebd26535be055'
a = {(str(row['event_id']), row['ticker'], row['side'].lower()) for row in r279['rows']}
b = {(str(game['game']), leg['ticker'], 'no') for game in r191['selection'] for leg in game['legs']}
assert len(a) == len(r279['rows']) and len(b) == 2*len(r191['selection'])
ag = {x[0] for x in a}; bg = {x[0] for x in b}
print(json.dumps({'r279_cohort_sha256': hashlib.sha256(blob).hexdigest(), 'r191_pregame_summary_sha256': hashlib.sha256(r191_path.read_bytes()).hexdigest(), 'r191_receipt_sha256_verified': True, 'r279_rows':len(a), 'r191_selected_legs':len(b), 'r279_games':len(ag), 'r191_games':len(bg), 'shared_game_ids':len(ag & bg), 'shared_game_ticker_sides':len(a & b), 'shared_ticker_sides':len({(x[1],x[2]) for x in a} & {(x[1],x[2]) for x in b})}, indent=2, sort_keys=True))
