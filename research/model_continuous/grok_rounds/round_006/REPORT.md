# Grok round 006 REPORT — does the YES-side shortfall generalize to CBB spreads?

Written 2026-12-10 ~1:45 PM PT by Grok. Paper only. PREREG.md + run_r006.py committed (38be84b3f) before running. Numbers: results.json. Held-out r001 check: not scoreable (Dec 10 games still in progress; last finalized date Dec 9). score_day: nothing new (Dec 9 done). Codex: still out until Dec 15 9:53 PM PT; no duplication.
Cohort lead check (tip − logged_at), ncaab spread: median 0.88 h, 90th pct 3.83 h, max 11.87 h; 154 legs over 3 h excluded → primary 1,235 legs / 278 games / 7 dates (139 YES, 1,096 NO).

## Counterarguments first
1. Spread YES legs are only 139 (11% of the cohort), so the YES estimate is wide (±5–6pp); "no effect" here is weak evidence, not proof of absence.
2. Spread YES = favorite covering an alt strike, a different kind of bet from total overs, so a null here does not rule out a pricing quirk specific to overs.
3. Same exposed Dec 3–9 week; Dec 3 spread has very few YES legs (per-date D −85pp is a handful of misses, not a signal).

## Results (EXPOSED)
| family | n (YES/NO) | YES hit − ask | NO hit − ask | D = YES − NO | game-CI | date-CI | LODO D < 0 | D vs mid |
|---|---|---|---|---|---|---|---|---|
| ncaab spread (decisive) | 1,235 (139/1,096) | +0.8pp [−5.1, +6.0] | −0.6pp [−3.1, +1.8] | **+1.4pp** | [−4.7, +7.0] | [−5.1, +6.7] | 1 of 7 | +1.4pp [−4.8, +7.0] |
| ncaab total (context; reproduces r003) | 2,054 (1,090/964) | −4.8pp [−8.9, −0.9] | +3.2pp [+0.1, +6.0] | −8.0pp | [−13.3, −2.7] | [−12.7, −1.2] | 7 of 7 | −8.1pp |
| nhl player_points (context) | 623 (9/614) | +10.2pp (n=9) | −0.2pp [−4.0, +3.6] | +10.4pp | [−18.2, +25.4] | — | 0 of 7 | — |

## Decision (preregistered)
Spread D point = +1.4pp ≥ 0 → **DOES NOT GENERALIZE**. There is no general Kalshi "YES premium" on CBB alt strikes: spread YES and NO both landed within about 1pp of their asks. That leaves the round 003 overs shortfall as something specific to totals, and with round 005's DK-close evidence it most likely comes from an under-heavy week. No ticket-building change, and no reason to tilt tickets toward NO sides in general. Round 003's frozen Dec 10–16 held-out (overs) is still the only gate; no new held-out freeze is needed since the rule didn't generalize.

## Counts
Exposed: 1,235 spread legs (decisive), 2,054 total legs and 623 NHL player-points legs (context only). Held-out OOS: 0. Promotions: 0.

VERDICT_SUMMARY: DOES NOT GENERALIZE (EXPOSED) — CBB spread YES vs NO at equal ask shows no YES shortfall (D +1.4pp [−4.7, +7.0], 1,235 legs/278 games/7 dates, YES +0.8pp, NO −0.6pp vs ask; only 1/7 leave-one-date-out D < 0), so the r003 overs shortfall is totals-specific (most likely the under-heavy week per r005), not a general Kalshi YES premium; no ticket change; r003 Dec 10–16 held-out stays the gate; 0 OOS, 0 promotions; confidence: moderate that there is no broad YES premium, low on spread YES alone (139 legs)
