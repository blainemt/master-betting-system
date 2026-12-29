# Preregistration: tennis heavy-favourite forward test (paper only)

**Frozen:** Wed Dec 9 2026, 5:15 AM PT (13:15 UTC), before any Dec 10 2026 match. **Owner:** Edge Scout (new-markets intake,
from New Markets Scout, consolidation pass 2). **Paper only: no stakes, no orders, no bets.**
Once committed, this file is not edited. Any change is a new dated addendum that says what changed and why, and it applies only to
legs whose snapshot comes after the addendum.

## 1. Background (from research/new_markets/RANKED.md, commit b30e4ccde)
Retrospective Kalshi data (Aug–Dec 2026, price = last hourly candle ending at least 6 h before the market's early close):
favourite side with mid >= 0.90, one leg per match:

| Tier | n matches | All-in cost | Hit | EV per $1 contract |
|---|---|---|---|---|
| All tennis | 457 | 0.939 | 0.958 | +1.5c, 95% CI [-0.4, +3.3]c |
| WTA tour | 87 | 0.937 | 0.977 | +3.6c |
| ATP Challenger | 156 | 0.942 | 0.962 | +1.6c |
| ITF (men) | 180 | 0.939 | 0.961 | +1.8c |
| ATP tour | 34 | 0.933 | 0.882 | -5.5c |

By month, all tiers: Sep -0.4c (47), Oct -0.3c (47), Nov +0.9c (172), Dec +2.7c (172). Not significant, mostly Nov–Dec, and the
ATP tour was negative, so the retrospective is a lead only. This forward test is the out-of-sample check.

## 2. Hypothesis
For **ATP Challenger, ITF (men and women) and WTA** match-winner markets where the favourite's Kalshi mid is **>= 0.90 at the
T-6 h snapshot**, buying the favourite at the **executable ask plus the taker fee** has a **positive expected profit per contract**:
E[hit - cost] > 0.

## 3. Leg-selection rule (frozen)
- **Tiers / series:** KXATPCHALLENGERMATCH (ATP Challenger), KXITFMATCH (ITF men's singles), KXITFWMATCH (ITF women's singles),
  KXWTAMATCH (WTA tour).
- **Excluded tiers:** KXATPMATCH (ATP tour; negative in the retrospective, -5.5c on n=34) and all doubles series.
- **Scheduled start** T_start = Kalshi `occurrence_datetime` (fallback `expected_expiration_time`). This is the scheduled start,
  not the actual close.
- **Snapshot time** T_snap = T_start - 6 h. **Snapshot price** = the yes bid / yes ask at the close of the last hourly candle
  ending at or before T_snap, and no more than 90 min before T_snap. If no such candle exists, the match is not logged.
- **Snapshot must be after the freeze:** T_snap >= Dec 9 2026 5:15 AM PT (13:15 UTC). Matches whose T_snap is earlier are never
  part of the test, even if captured by a dry run.
- **Favourite** = the one of the two player contracts with the higher mid, mid = (bid + ask) / 2.
- **Qualifies if all of:** favourite mid >= 0.90; two-sided quote (0 < bid < ask < 1); spread ask - bid <= 0.05.
  Heavy favourites failing only the spread rule are recorded with `qualifies=false` for audit and are **not** scored.
- **One leg per match:** only the favourite contract.
- **Settlement exclusions:** legs whose result is `scalar` (Kalshi fair-price settlement, which covers walkovers, retirements
  before completion and cancellations per the market rules) are **excluded** from scoring and counted in the report.
  Legs settled `yes` = hit 1, `no` = hit 0.
- **No substitutions:** the rule is not changed after the freeze (no re-tuning of the 0.90 threshold, 6 h offset or spread cap).

## 4. Cost definition
cost = ask + fee, with the Kalshi taker fee **fee = 0.07 x ask x (1 - ask)** per contract (quadratic fee, fee_multiplier 1,
verified on KXITFMATCH series metadata Dec 9). ask = the favourite's yes ask at the snapshot candle.

## 5. Primary metric and test
- **Primary metric:** mean over scored legs of (hit - cost), in dollars per $1 contract.
- **Test:** one-sided test of H0: E[hit - cost] <= 0 vs H1: > 0, at alpha = 0.05, using a **match-clustered bootstrap**
  (one leg per match, so legs are the clusters; 4,000 resamples, seed 9). Report the **one-sided 95% lower bound** (5th percentile).
- **Minimum sample:** 300 scored legs.

## 6. Pass/fail thresholds and stopping rule
- **One interim look** is allowed when **150** scored legs are reached. Stop early for **futility** only if the interim point estimate
  mean(hit - cost) < 0 **and** the one-sided 95% upper bound < 0. There is no early pass at the interim.
- **Final look at 300 scored legs** (or later, at the first grading after 300):
  - **PASS:** mean(hit - cost) > 0 and one-sided 95% lower bound > 0.
  - **FAIL:** mean(hit - cost) <= 0.
  - **INCONCLUSIVE:** mean > 0 but the lower bound <= 0. Close the test as "not shown". Do not extend it unless a new dated
    addendum, written before any extension, preregisters a new stopping point.
- **No other peeking.** `report` may be run at any time, but its output is only used for a decision at the interim (150) and the
  final (300) looks. Look counts for multiple-comparison purposes: 2 looks.
- **Secondary (descriptive only, no verdict):** the same metric by tier and by month.

## 7. Expected pace
Logger dry run (retrospective, snapshots Dec 8 02:00 UTC to Dec 9 13:00 UTC, about 35 h): 69 qualifying heavy-favourite legs
(ITF men 33, ITF women 32, Challenger 4; WTA 0 open, off-season). That is roughly 45 per day if it holds, so 300 legs would take
about 7 days and the interim 150 about 3-4 days. Supply is uncertain (tournament calendars, WTA return around the January
Australian Open).

## 8. Data sources and logging plan
- **Source:** Kalshi public market-data API, read-only, no auth:
  `GET /events?series_ticker=...&with_nested_markets=true` (markets, start time, status, result),
  `GET /markets/candlesticks?market_tickers=...&period_interval=60` (hourly bid/ask candles).
- **Logger:** `research/edge_scout/new_markets/tennis_heavyfav_logger.py` (new file). **Not scheduled.** Run by hand at least
  every 24 h (lookback 36 h, so a missed day can still be captured from candle history).
  - `python3 tennis_heavyfav_logger.py capture`: appends one row per match with a heavy favourite at its T_snap to
    `tennis_heavyfav_legs.jsonl` (series, tier, event, ticker, T_start, T_snap, candle end, bid, ask, mid, cost, qualifies, exclude_reason).
  - `python3 tennis_heavyfav_logger.py grade`: appends settled results for qualifying legs to `tennis_heavyfav_settled.jsonl`
    (result, settlement value, hit, cost, pnl, scalar_excluded).
  - `python3 tennis_heavyfav_logger.py report`: n, hit, mean cost, mean(hit - cost), one-sided 95% bounds, and a look label
    (NO LOOK / INTERIM allowed / FINAL).
- Both JSONL files are append-only. Duplicates are prevented by event ticker (report also de-duplicates).
- Logger outputs are gitignored-style scratch until grading; keep them small (only heavy-favourite matches are recorded).

## 9. Paper only
This is a paper test. No stakes, no orders, no RFQs, no bets. A PASS only puts the theory on Edge Scout's leaderboard for review;
it does not authorise betting.

## 10. Known caveats
- The snapshot is 6 h before **scheduled** start. If a match starts early (e.g. a previous match on the court finishes early), the
  snapshot could be closer to the actual start; if delayed, further away. Same rule for all legs.
- Hourly candles: the quote is the candle close, not a guaranteed fill at that ask.
- Combo pricing (RFQ maker markup) is not part of this test. It tests single-leg value against the single-market ask + fee.
