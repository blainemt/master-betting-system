# Round 041 PREREG — do the pairs-first edges survive without the unsupported same-player "pairs" markup discount? Co-primary re-score of 3-game 500x/1000x (and 2-game 50x/100x) under the fitted pairs term and the pairs term = 0, plus a maker-charges-for-correlation scenario (paper)
Written Dec 16 2026 ~2:33 AM PT, before any round-041 build or score. Prompted by research/blindspots/2026-12-16_pairs-first-edge-rides-unsupported-pairs-markup.md (commit a7646c6ac): the markup's pairs term (−0.0137 per repeated-player leg) is fit on 236 fills, none containing an NHL PTS+AST same-player pair. The audit's live-quote step is NOT done: no quotes, previews, orders, sells or messages; no paid fetches; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; no frozen rule scored. Exposed data only (Oct 21 – Dec 14). Weak results are selection problems to solve, not evidence that big parlays don't work.

## Markups (each used for BOTH banding and payout, so builds are re-done, not just re-priced)
SMOOTH+KINK refit on round_033/fills_sides.csv: ln M = a + b·legs + c·maxgame + d·hasNHL + e·pairs + g·(−ln q) + h·max(0, −ln(q/0.001)); hasNHL = 1; pairs = same-player repeated legs on the ticket.
- **FIT (co-primary):** e as fitted (≈ −0.0137).
- **ZERO (co-primary):** e = 0, all other coefficients as fitted.
- **CORR (scenario, reported, no call):** e = +ln(1.070) = +0.0677 — makers fully charge the measured leg-level co-cash lift of NHL PTS+AST NO pairs (rounds 031/039, lift 1.070 [1.060, 1.080]).
- **CORRH (scenario, reported, no call):** e = +0.031, the audit's partial-charge value.

## Builds (as round 040)
3-game shapes on slates with >= 4 eligible games; 2-game shapes on slates with >= 3 (as round 037). 200 draws/date, 30 attempts, tier-1-first BASE vs all-pairs-first PAIR (round 036–040 order), same games per draw across arms. Main seed 41 for every markup; stability seeds 4101–4105 for FIT and ZERO.
Jobs: 3-game 500x [400, 640]; 3-game 1000x [800, 1280]; 2-game 50x [40, 64]; 2-game 100x [80, 128].

## Primary (2 comparisons × 2 markups)
3-game 500x PAIR − BASE and 3-game 1000x PAIR − BASE, date-equal weight (mean over dates of date-mean paired $1 diff, both built), date bootstrap 2,000 (seed 4139).
**A comparison is SUPPORTED only if the CI is above 0 under BOTH FIT and ZERO.** REFUTED if CI below 0 under both. Otherwise NOT SUPPORTED (state which markup fails). EMPTY rule as round 040 (< 500 matched tickets or < 3 hit dates). Seeds 4101–4105 per markup: SIGN-STABLE >= 4/5. Leave-one-date-out and top-date share reported.
## Secondary
- 2-game 50x and 100x PAIR − BASE under FIT and ZERO, same both-must-pass rule, both ticket-weighted (round 037 method) and date-equal reported; the call uses the date-equal statistic.
- CORR and CORRH: same comparisons, reported only.
- Per arm: build rate, legs, pairs, hit rate, median payout, R_adj [CI]. A composition check: PAIR − BASE difference in legs and pairs per ticket under each markup.

## Not a promotion
Exposed only. No live ticket change regardless of result. Frozen rules are not re-scored here (they are held-out only); this re-scores their in-sample basis.
