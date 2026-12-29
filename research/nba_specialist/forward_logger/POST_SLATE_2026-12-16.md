# Post-slate grading: Dec 16 2026 NBA slate (run Dec 17 2026, 8:17 AM PT)

Paper only. No DB access (grader audit db_touches = 0), no bets, no source edits.

## Result

- ESPN scoreboard: 13 NBA games on Dec 16 PT, all final (WSH@BOS 114-119, LAC@CHA 86-109, PHX@DET 120-108, GS@IND 106-129,
  CLE@ORL 130-112, DAL@BKN 124-118, SA@TOR 106-93, UTAH@CHI 96-131, MIA@MEM 106-113, NY@NO 114-113, SAC@OKC 102-113,
  MIL@HOU 111-122, LAL@MIN 121-118).
- **No forward-logged pre-tip legs exist for Dec 16.** The forward logger was built on the evening of Dec 16 (~8:40-8:50 PM PT,
  after tip) and its preregistered holdout starts 2026-12-17 (FORWARD_START). Dec 16 exists only as a post-tip dry run
  (dryrun/2026-12-16, captures at minutes_to_tip about -231), which never counts toward the holdout.
- `grade_slate.py --date 2026-12-16` (forward mode): 13 final games, 0 injury rows, 0 ladder legs graded. Created empty
  derived files under logs/2026-12-16/ (gitignored). Refreshed summary.md / summary.json.
- `grade_slate.py --date 2026-12-16 --dry-run` rerun so the LAL@MIN game (not final at the Dec 16 8:52 PM PT dry-run grade)
  is now graded: 13 final games, 5,690 ladder picks (5,520 hit/miss, 170 DNP), Kalshi-vs-box mismatches 0.

## Injury-listed players, played / DNP (dry-run captures, post-tip; descriptive only)

Consensus latest status per player, 148 players:

| Status | n | played | DNP |
|---|---|---|---|
| AVAILABLE | 22 | 19 | 3 |
| OUT | 124 | 0 | 124 |
| DTD | 1 | 0 | 1 |
| QUESTIONABLE | 1 | 1 | 0 |

- DTD: Lawson Lovering (MEM) did not play.
- QUESTIONABLE: Alex Caruso (OKC) played, 8 min.
- No OUT player appeared in a box score with minutes.

## Cumulative holdout metrics (summary.md)

All zero: clean blowout-minutes games 0/100, clean Q/DTD-mixture games 0/100, legs graded 0. Tests (a) low-alt-YES >=15% miss-rate
drop, (b) 40% empirical blend, (c) model_below_ask, (d) >15% trap filter (YES and NO), (e) 40-60c mid/main vs 70-95c alt ladder:
no forward sample yet. First graded forward slate will be Dec 17 2026 (3 games logged so far: POR@IND, DAL@PHI, ATL@DEN).

## Notable high-rated misses

None assessable: no pre-tip forward-logged legs for Dec 16, and post-tip dry-run asks are settled prices, so they cannot show a
pregame high-rated miss.

## Note for the next run

Dec 17 logs (logs/2026-12-17) show only the Dec 16 8:44/8:50 PM PT adhoc captures in logs/runs.jsonl. If no T-90..T-5 pregame runs
happen on Dec 17, the Dec 17 games will not be clean for the blowout or Q/DTD tests (those need T-5 closing lines, confirmed
starters and injury snapshots at <=T-30 and <=T-5).
