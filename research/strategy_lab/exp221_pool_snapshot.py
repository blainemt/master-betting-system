#!/usr/bin/env python3
"""Exp 221 D: one-shot read-only Dec 9+ pool snapshot, replacing the stopped Forward Tracker logger as a pool source.
Imports the tracker's own logger functions (cbb/props/finalize) UNCHANGED and calls them in-process, writing ONLY to
research/strategy_lab/pools/pool_<date>.jsonl. Does NOT run logger.py main (which appends a heartbeat to forward_tracker/runs.jsonl),
does NOT write forward_tracker/log.jsonl, starts no daemon. Network: public unauthenticated Kalshi GETs + ESPN scoreboard only.
Inputs on disk (read): data/predictions/{nba,nhl}_<date>.json (props), research/cbb_track_2026-11-30/shadow/forecasts.jsonl (CBB).
Same row schema/min_p (0.70) as log.jsonl. A snapshot is only as fresh as the model inputs: CBB forecasts last ran 2026-12-08 9:52 PM PT.
usage: python3 exp221_pool_snapshot.py --dates 2026-12-09 [--sports ncaab,nba,nhl]
"""
import sys, os, json, argparse, collections
sys.dont_write_bytecode = True
from datetime import datetime, timezone
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FT = ROOT / 'research' / 'forward_tracker'
sys.path.insert(0, str(FT)); sys.path.insert(0, str(ROOT))
import ft_common as C
import logger as LG

ap = argparse.ArgumentParser()
ap.add_argument('--dates', required=True); ap.add_argument('--sports', default='ncaab,nba,nhl')
ap.add_argument('--min-p', type=float, default=0.70); ap.add_argument('--slot-min', type=int, default=60)
a = ap.parse_args()
now = datetime.now(timezone.utc); dates = a.dates.split(','); sports = a.sports.split(',')
P = LG.load_params(); stats = collections.Counter(); rows = []
for lg in ('nba', 'nhl'):
    if lg in sports: rows += LG.props(lg, dates, now, P, stats, status='open')
if 'ncaab' in sports: rows += LG.cbb(dates, now, stats)
rows = LG.finalize(rows, now, a.slot_min, a.min_p, 'sl_pool_snapshot')
out = HERE / 'pools' / f'pool_{dates[0]}.jsonl'
n_new, n_dup = C.append_rows(out, rows)
print(json.dumps(dict(out=str(out), dates=dates, candidates=len(rows), appended=n_new, unchanged_or_dup=n_dup,
                      by_sport=dict(collections.Counter(r['sport'] for r in rows)), games=len({r['game_id'] for r in rows}), skips=dict(stats)), indent=1))
