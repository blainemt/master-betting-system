# Prereg — Sweep 15 / Edge Scout E1: NBA wide-spread Kalshi legs, sub-0.80 model p
Frozen: 2026-12-08 ~3:10 PM PT, before any NBA game tipping on or after Dec 8 PT has started or settled.
Author: Kalshi Market Scout (executor). Paper only. Read-only inputs.

## Claim under test (Edge Scout E1, relayed Dec 8)
"NBA wide-book Kalshi legs hit well above model p but mostly sit below the 0.80 floor." Question: is a sub-0.80
model-p, wide-spread slice +EV after the Kalshi taker fee?

## Edge Scout's source (as found)
- No LEADERBOARD.md or E1 write-up exists in research/edge_scout/ (untracked dir: edge_lib.py + work/*.pkl only, mtimes Dec 8 2:59 PM PT).
- Their data: `research/edge_scout/work/ft_legs.pkl` built by `edge_lib.ft_legs()` from `research/forward_tracker/log.jsonl`
  (last pre-tip snapshot per leg) + `research/forward_tracker/results.jsonl`. NBA rows there: tip dates Dec 3–7 PT, 2,455 legs, 18 games.
- => IN-SAMPLE = NBA legs with tip date (PT) Dec 3–7 2026. These are already seen by Edge Scout; nothing is concluded from them alone.

## What I looked at before freezing (no outcomes)
Field semantics only: logger.py logs side-specific `yes_ask/yes_bid` and `no_ask/no_bid` (so NO-leg `ask` is the real NO ask, not the YES price);
in-sample spread distribution (1¢: 1428, 2¢: 574, 3¢: 234, 4¢: 93, 5–9¢: 69, ≥10¢: 57 incl. one-sided no-bid markets up to 94¢) and
model-p × spread counts. I did not look at in-sample hit rates or P&L before freezing.

## Legs
- Source: `research/forward_tracker/log.jsonl`, sport == nba (player props: points/rebounds/assists/threes, YES and NO sides).
- Snapshot: each leg's (`ticker:side`) LAST row with logged_at < tip (same rule as grader.py / edge_lib).
- Price = that row's side-specific `ask`; bid = side `bid`; spread = ask − bid (in cents, rounded).
- Model p = `model_p` (raw model for that side). cal_p reported as secondary only.
- Outcome: Kalshi settled `result` from `research/forward_tracker/results.jsonl`; for tickers missing there, public
  Kalshi GET /trade-api/v2/markets/{ticker}. y = 1 if result == side. Voided/scalar/unsettled legs dropped and counted.
- Game key: (sport, event_ticker.split('-')[1]) — e.g. ('nba','26DEC03CLECHI'). All CIs clustered on it.

## Buckets
- Spread: 1¢, 2¢, 3¢, 4–9¢ ("wide"), ≥10¢ ("very wide / one-sided"). Wide-all = ≥4¢.
- Model p: <0.70, 0.70–0.80, ≥0.80.

## Primary test (one)
Slice S* = NBA, spread ≥ 4¢, model_p < 0.80. Metric: ROI after fee at the logged ask, 1 contract per leg:
ROI = Σ(y − P − fee) / Σ(P + fee), fee = ceil_to_centicent(P + 0.07·P·(1−P)) − P (centicent = $0.0001).
95% CI: game-clustered bootstrap (5,000 resamples of games, seed 20261208), percentile.

## Secondary (descriptive, no claims)
Per spread bucket × model-p band: n, games, hit rate, mean model_p, mean ask, hit − model_p, hit − ask, ROI after fee, CI.
Also S* split by side (yes/no) and S* restricted to 4–9¢ (excluding one-sided ≥10¢ books).

## Split
- In-sample: tip dates Dec 3–7 PT (Edge Scout's data).
- Fresh OOS: tip dates Dec 8–21 PT. Interim look allowed on/after Dec 15 PT (labeled interim); final on/after Dec 22 PT.

## Decision rule / confidence bar
- "+EV shown" only if OOS S* has ≥ 30 games, ≥ 5 games containing a miss, AND the clustered 95% CI lower bound on ROI > 0.
- "−EV shown" if the OOS CI upper bound < 0 under the same size bar.
- Otherwise "not shown" (too small or CI spans 0). In-sample alone can never yield "+EV shown".
- Caveat fixed in advance: a wide spread on a last pre-tip snapshot may be stale (unchanged legs aren't re-written), so a fill at
  that ask isn't guaranteed. Any positive result must then be rechecked against real fills before Bet Placer uses it.
