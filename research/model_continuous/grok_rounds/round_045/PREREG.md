# Round 045 preregistration (paper only)
Written Dec 16 2026 ~3:40 AM PT before any round 045 build. Third round under EXPONENTIAL_LOOP.md; ledger read first (as of decaf3e4b). Blindspots pass 158 (c6bd43b0d) is added to the battery.
No live quote, preview, order or sell. No paid fetch. Exposed slates Oct 22 – Dec 14 only (date <= 2026-12-14). No frozen rule scored.

## Common design (as rounds 043/044)
Pool, tiers, bands and smooth+kink fit as before. 200 draws/date, arms share games within a draw, 30 build attempts, seeds 45 + 4501–4505. Paired $1 P&L difference, date-equal weight, 2000-rep date bootstrap. R_adj = hits / Σ(1/pay), date bootstrap.
Battery (all must pass for SUPPORTED): pricing settings per test; LOSO keeps sign; top date ≤ 50% of the gain; 4+ game slates CI excludes 0 (1 for R_adj); 5 seeds keep sign; halves same sign; build ≥ 10% and ≥ 3 hit dates; **new (pass 158): estimate without the top 2 dates keeps the sign, reported with its CI, plus the top-date share**; looks count. Call rules as round 044 (SUPPORTED / FRAGILE (named) / REFUTED / INCONCLUSIVE / EMPTY).

## T1 — legs-per-game slope refit (L07/L23 pricing)
Refit ln M = a + b_n·n + b_mg·maxgame + g·(−ln q) + h·kink on the 38 real fills with maxgame ≥ 10 (24 include NHL). Result before building: b_n = +0.0081, b_mg = +0.0281 (se 0.0097). ANCH10 = ln 2.65 + b_n·(n − 33) + b_mg·(maxgame − 3) (anchor at the 4 real NHL prop fills, as round 044). Adverse ANCH10H uses b_mg + 1 se (+0.0378). Round 044's ANCH (b_mg +0.0392) is reported for reference.
Re-price 2-game 50x and 100x tier-1-first under ANCH10: SUPPORTED above implied only if R_adj CI > 1 under ANCH10 and ANCH10H and the battery passes.

## T2 — rung/ask trim (L02 extended, from 044 Who missed)
Groups: 1+ rung legs; legs asked above .93. Each group is dropped on Nov 19 – Dec 14 only if its Oct 22 – Nov 18 bust-minus-implied exceeds the pool's first-half excess (fixed before scoring). DROP2 (tier-1-first without the dropped groups) vs BASE at 2-game 50x and 3-game 500x, second half only, co-primary FIT and ZERO. If no group qualifies: NOT RUN.

## T3 — CAP's own price (L20)
CAP R_adj vs 1 at 4-game 250x and 5-game 250x (ZERO; CAP has no repeated players). SUPPORTED above implied only if both CIs > 1 and the battery passes. BASE R_adj reported.

## T4 — pairs-term breakeven (L16)
PAIR (all same-player pairs first, round 037 arm) vs BASE at 2-game 50x under pairs term e ∈ {−0.0137 (FIT), 0, +0.010, +0.020, +0.031, +0.045, +0.068, +0.100}. Breakeven e* = the linear-interpolated zero crossing of the date-equal diff; CI from a joint date bootstrap over the grid; per-seed e*. Compared with +0.031 (half lift) and +0.068 (full lift). Also e* without the top 2 dates. Descriptive (no SUPPORTED call): "needs makers to under-charge overlap" if e* CI upper < +0.068.

## T5 — single-game vs 2-game (L06 falsification)
1-game tier-1-first (the first game of the draw's 2-game set) vs 2-game tier-1-first, at 50x under ANCH10 (primary) and ANCH (reference); 20x (16–26x) as secondary in case 1-game cannot reach 50x. Paired $1 diff (1-game − 2-game) plus each arm's R_adj. If the concentration mechanism holds, 1-game wins on R_adj.

## Pass 158 on surviving leads
Report without-top-2-dates and top-date share for every lead still SURVIVING/FRAGILE in the ledger that this round re-scores (L16 via T4 at e = 0 and FIT; L20 via T3). Record pass 158 in L16.

## Who missed
Most damaging busted legs across round 045 tickets, why, and any pregame bucket that separates them, else "none found yet". Quiet-night signals stay parked (L09).
