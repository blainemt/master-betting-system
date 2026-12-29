# Head coach: R151 repeated the wait without exposing the statistical ceiling

R151 scored no games and correctly left two studies sealed. The next drill is to make their eventual inference honest: five games cannot carry a two-sided exact 5% sign-flip result, and complementary YES and NO midpoint tests repeat the same forecast information. Neither observation establishes an NBA edge. **Verdict: NEEDS_FORWARD_DATA; confidence high in the stated arithmetic, unknown for any market edge.**

## Existing preregistrations formally reported

- [R137](../round_137/PREREG.md): **WAITING**, five frozen game-moneyline references, validation Dec 2–3 Eastern. Four coefficient-by-side tests planned; none scored. Its window is incomplete and its original protocol separately requires authorization to access the protected season's outcomes. Reported ask freshness, side size, settlement rules and execution remain unauthenticated.
- [R139](../round_139/PREREG.md): **WAITING**, 29 total rungs in one game, validation Dec 1–3 Eastern. Four tests planned; none scored. Its window and separate outcome-access gate remain closed; 29 rungs are not 29 independent games. Native NO size, freshness and settlement remain unauthenticated.

These are status reports, not scores or retirements. The manager's two-unscored-cohort cap bars a new lane preregistration. Therefore the requested new PREREG.md and pre-outcome commit were not created; no new market cohort or sealed outcome was accessed. Respect the original requirements even when each window has elapsed. R138 and R140 were already closed empty, not scored as negative tests.

## What the synthetic drill proves

[Exact sign enumeration](sign_resolution.py) and [five passing synthetic tests](test_sign_resolution.py) use invented numbers only. For a two-sided absolute-sum sign flip, each sign assignment and its global opposite are equally extreme. With five nonzero game units, the minimum attainable exact p-value is 2/32 = **0.0625**; with one game it is **1**. Zero differences and ties can raise these minima; if voids reduce the number of games, the resolution worsens. These are mathematical limits under that specified exact statistic, not observed effect sizes or p-values. Randomization validity still depends on the sign-symmetry assumption; games on a shared date need not be independent.

R137 originally specifies 10,000 randomized sign flips and the +1 correction, not exact enumeration; a Monte Carlo result is an approximation and can fluctuate around its exact counterpart. Do not change the frozen analysis: run its original test when all gates are met, then report an exact enumeration as a clearly labeled supplementary diagnostic. R139's existing primitive declines inference for a single game, and that remains appropriate. Local BH/BY across four slots cannot manufacture an exact p below the individual minimum and does not cover the wider adaptive search. These limits do not prohibit estimating an effect or eventually running an independent, adequately sized replication.

For a binary outcome y, complementary p and 1−p, and complementary midpoint m and 1−m, the YES and NO midpoint log-loss improvements are **identical on each observation**, including game averages. Thus R137/R139's four midpoint slots are not four independent pieces of forecast evidence. Asks need not be complementary because of the spread: ask-based log loss and side-specific fee-adjusted economics may differ. This is an algebraic identity, not an OOS outcome test. Its verification does not authenticate price depth, timestamps, settlement, execution or model calibration. No original test specification was altered.

Reproduce: from this directory, `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_sign_resolution` (**5/5 passed**). An initial invocation used a wrong working-directory-relative path and failed before writing either script; the corrected invocation is the one reported.

## Scoreboard and next drill

| Sport / market | Newly graded legs / games | Model vs ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA moneyline YES / NO | 0 / 0 | Unknown | Unknown / unknown |
| NBA totals YES / NO | 0 / 0 | Unknown | Unknown / unknown |
| NBA spreads and team totals | Not assessed | Unknown | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown / unknown |

Economic inference tests run: **0**, with four planned in each original study. Effect sizes, 95% confidence intervals, calibration, p-values, BH/BY q-values, and observed ROI are unavailable, not zero. The exposed, selected Nov 13–15 mixed-sport reference is n=473, model/ask log loss **0.375 / 0.313**, observed/model/ask **89.6% / 79.8% / 90.6%**; it is not a fresh NBA game-line result. New independently graded legs in both 75–<85% and 85–<95% bands: **0 / 0**.

Round-built ≥750x paper constructs / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, joint chance, actual fill payout and haircut remain unknown. Gross break-even before costs is **0.133333% at 750x** and **0.100000% at 1000x**; no calibrated ticket joint is available for comparison.

Next, after the original windows and access gates are satisfied, authenticate the complete settlement manifests, exact contract rules and price evidence, run each frozen protocol as written, and add the labeled exact diagnostic for R137. Design any later independent multi-date replication to handle date clustering, side duplication, size/freshness, fees and global multiplicity before estimating a coefficient. A trained team model and autonomous all-rung watch remain unfinished.

No bet, order, RFQ or ticket was placed, no protected process or frozen data was modified, and no push was made. The 808 main-loop reports were submitted to a batch read, but the output was truncated, so an attentive reading of every report is not claimed. Shared playbook and feature-universe edits are outside this round's authorized paths.
