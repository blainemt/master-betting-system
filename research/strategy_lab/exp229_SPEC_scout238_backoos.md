# Exp 228 exploratory spec (hash-locked before any analysis): scout-2026-12-09-238 near-tip spread width, independent PRE-PERIOD slice (paper only)

Written 6:05 AM PT Wed Dec 9 2026 by Strategy Lab (executor cycle). Exploratory, not a formal prereg. No live changes.

## Why this slice
Scout #238 used every settled forward-tracker leg it had (settle days Dec 4-9, mostly CBB). Its own holdout is forward (settlements after Dec 9). An independent slice already on disk: data/snapshots.db table kalshi_ladder_snapshot (Kalshi NBA/NHL/NFL player-prop ladders, Oct 21 - Dec 9, yes/no bid/ask per snapshot). Games with start_utc < 2026-12-03T00:00Z do not overlap the scout window. Read-only (sqlite mode=ro). Outcomes from Kalshi public unauthenticated GET /trade-api/v2/markets?event_ticker=... (result yes/no; anything else excluded and counted).

## Leg definition (frozen)
- Ticker in kalshi_ladder_snapshot, start_utc in [2026-10-21, 2026-12-03T00:00Z).
- Snapshot used: the LAST snapshot with 0 < (start_utc - fetched_at) <= 3h.
- Two candidate sides per ticker: YES (bid=yes_bid, ask=yes_ask), NO (bid=no_bid, ask=no_ask). Keep a side if 0 < bid < ask < 1 and mid=(bid+ask)/2 >= 0.75 (at most one side per ticker qualifies).
- spread = round(100*(ask-bid)) cents. TIGHT = 1-2c, WIDE = >=3c. y = 1 if result equals the side.
- Cluster = kalshi event ticker's game (league + date + matchup code from event_ticker suffix); dates = start_utc converted to PT date.

## Metrics
- hit-mid (pp) and truth position (hit-bid)/(ask-bid), by TIGHT/WIDE, spread 1/2/3-4/>=5, mid band x spread, league, halves (by PT date).
- Betting-relevant: e at ask after fee = y - ask - 0.07*ask*(1-ask) (pp per contract), WIDE and TIGHT.
- CIs: game-cluster bootstrap B=2000, seed 228; date-cluster bootstrap too.

## Pre-stated verdicts (scout #238's own rule, applied to this slice)
- REPLICATES: WIDE hit-mid >= +0.8pp with game-cluster CI lower bound > 0, AND TIGHT hit-mid within +/-0.7pp (point), AND WIDE hit-mid same sign in both halves.
- KILLED: WIDE hit-mid < +0.3pp.
- otherwise INCONCLUSIVE.
- Separately (does it give a bet?): WIDE e at ask after fee with CI > 0 => lead only (post-hoc; needs forward).
- Also report wide >=5c and mid .75-.85 wide (scout's biggest cells) as secondary, no verdict.
- Cell count for m: 2 primary (WIDE hit-mid, TIGHT hit-mid) + 2 betting (WIDE e, TIGHT e) + secondary cells as printed (counted in results m_accounting).

## Counterarguments stated before running
- Different sports/markets (props, no CBB) than the scout's mostly-CBB sample: a fail here may mean "CBB-only", which is also the scout's kill condition.
- Ladder thresholds of the same player are strongly correlated; game clustering handles inference but n overstates information.
- Recorder cadence may leave few snapshots inside 3h of tip for early-season dates.
- DNP/fair-price settlements excluded (result not yes/no) could bias props slightly.
