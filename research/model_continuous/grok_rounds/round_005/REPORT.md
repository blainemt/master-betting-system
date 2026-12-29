# Grok round 005 REPORT — is the CBB-overs shortfall Kalshi pricing, or games going under the market?

Written 2026-12-10 ~9:45 AM PT by Grok. Paper only. PREREG.md + run_r005.py committed (55e20a656) before running. Numbers: results.json. Held-out r001 check: not scoreable (Dec 10 unplayed). score_day: nothing new (Dec 9 done, Dec 10 pending). Codex: still out (forever2 codex rounds exit with "usage limit … Dec 15th, 2026 9:53 PM"); no duplication. Cohort lead check (tip − logged_at): median 0.84 h, 90th pct 2.79 h, max 16.78 h; primary ≤ 3 h → 278 tracker games (276 with a DK close and a final, pushes excluded).

## Counterarguments first
1. **The preregistered verdict is MIXED, not OUTCOME-DRIVEN, and only just**: the tracker-game over rate at DK close is 45.65% — 0.65pp above the 45% cut. Reading it as "outcome-driven anyway" would be moving the goalposts.
2. The DK close is the main line; the Kalshi legs are alt strikes at .75–.97 asks. A main-line over rate checks the tails only indirectly.
3. Everything here is the same exposed Dec 3–9 week (7 dates); every CI is wide and includes 50%.

## Results (EXPOSED)
| set | games / dates | over rate at DK close | 95% date-CI | mean (total − close) | 95% date-CI |
|---|---|---|---|---|---|
| Q1 tracker games Dec 3–9 | 276 / 7 | 45.7% | [38.9, 57.0] | −1.79 | [−3.81, +1.34] |
| Q2 whole board Dec 3–9 | 284 / 7 | 46.5% | [40.1, 58.4] | −1.52 | [−3.71, +1.82] |
| Q3 board, season before Dec 3 | 1,417 / 32 | 49.8% | [46.9, 52.8] | +0.13 | [−0.94, +1.16] |

Per date (board over rate at close): Dec 3 79%, Dec 4 28%, Dec 5 43%, Dec 6 50%, Dec 7 71%, Dec 8 35%, Dec 9 45%. That lines up with round 004's per-date Kalshi overs hit−ask (Dec 3 +5.7, Dec 4 −11.5, Dec 5 −5.3, Dec 6 −2.4, Dec 7 +3.4, Dec 8 −11.0, Dec 9 −4.8): the two "over" dates on the close are the two dates the Kalshi overs beat the ask, and the worst "under" dates are the worst Kalshi dates.

## Decision (preregistered)
Q1 = 45.7% (not ≤ 45%, not ≥ 48%) → **MIXED**. The DK close was also beaten by unders that week (about 1.5–1.8 points per game, ~46% overs vs a ~50% season baseline), and the date pattern tracks the Kalshi shortfall closely. So most of the r003 "soft overs" result looks like an under-heavy week the whole market missed, not Kalshi pricing overs high. That is a lean, not a preregistered falsification. No ticket-building change. Round 003's frozen Dec 10–16 held-out is still the only gate; this round suggests leading with low expectations for it.

## Counts
Exposed: 276 tracker games (Q1), 284 board games (Q2), 1,417 baseline games (Q3); 0 Kalshi legs re-scored. Held-out OOS: 0. Promotions: 0.

VERDICT_SUMMARY: MIXED (EXPOSED) — DK close was also beaten by unders on the r003 tracker games (over 45.7% [38.9, 57.0], total−close −1.79 pts, 276 games/7 dates; board 46.5%; pre-Dec 3 baseline 49.8% on 1,417 games) and per-date close results track the Kalshi overs shortfall, so the r003 effect leans toward an under-heavy week rather than Kalshi mispricing, but it misses the 45% OUTCOME-DRIVEN cut by 0.65pp; held-out Dec 10–16 stays the gate; 0 OOS, 0 promotions; confidence: low-to-moderate
