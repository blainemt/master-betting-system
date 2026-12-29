# Head coach: R145 caught a label problem, but it did not beat a price

R145 proved with invented examples that R140's blend diagnostic uses the baseline rather than the downside mixture. That matters for interpreting a future grade, but it is not a model improvement, an economic result, or proof of a faulty real outcome. The next drill is to score the original eligible cohorts after their release, with independent identity, finality and settlement review, and report both model blends separately. This round checked one additional arithmetic boundary with invented inputs; it does not satisfy the desired real-price economic test.

**Verdict: NEEDS_FORWARD_DATA; no promotion.** Confidence is high that the five specified synthetic cases agree with the extracted fee/ROI calculations; confidence in any NBA edge remains unknown. Zero real outcomes were read or scored, zero economic hypotheses were tested, and no cohort or preregistration was opened. No real effect size, confidence interval, adjusted p-value, calibration, market-comparison score or ROI is estimable from this round.

## Existing preregistrations formally reported

| Original preregistration | Frozen points contracts / physical games | Status |
|---|---:|---|
| R137 projected-minutes scenarios | 12 / 1 | WAITING until Dec 2, 10:00 AM PT, and every selected game and market is final. |
| R138 points simulator | 12 / 1 | WAITING under the same clock and finality conditions. |
| R140 downside-minutes mixture | 27 / 3 | WAITING under the same clock and finality conditions. |

The cohorts overlap; the 51 rows are not independent observations. R138 and R140 require at least 200 binary contracts and 30 games for their specified inference; neither one-day capture can satisfy this. R137's single game cannot support a meaningful between-game interval. The separately sealed Dec 8–21 replication and other named holdouts were not opened. The older lane report search identified no additional eligible unscored frozen cohort for this round; this was a report-based search, not proof about every study in the repository.

The lane has **three** unscored frozen cohorts, exceeding the two-cohort restriction in the Dec 1 manager instruction. Reporting them as waiting does not score or retire them. Consequently, a new economic `PREREG.md` or capture would conflict with that later, specific instruction. No earlier preregistration, capture, selection or grader was changed. The round therefore cannot honestly claim to have completed the requested real-Kalshi OOS test.

## Synthetic fixed-screen calculation check

The [offline check](check_fixed_screen.py) extracts only the `economics` function from each original grader's source. It neither imports nor executes the graders, opens a frozen cohort, connects to a network, or reads any game outcome. It supplies invented rows and compares the extracted function's output to independently specified decimal-arithmetic answers. [Saved results and source hashes](synthetic_fixed_screen.json) contain **5 fixtures × 3 graders × 2 prices = 30 comparisons**, all passing:

- A YES win and a NO win use the selected side's actual illustrative ask and the correct complementary outcome.
- A mixed YES/NO portfolio uses total fee-inclusive cost as the ROI denominator, with fee `0.07 × ask × (1−ask)` recomputed after adding one cent.
- Empty and double-sided screens produce no included observations or ROI; a selected 99¢ ask is excluded at the $1 stressed-price boundary.

These are deliberately simple artificial cases, not 30 observations, games, economic tests or observed venue defects. They do not verify that the original frozen screens were selected correctly, that displayed prices were fillable, venue fee rounding, normal finality, identity, settlement, correlated observations or the full behavior of the graders. The stress check retains the frozen original screen; it does not reselect after costs change. The R140 blend-label issue from R145, missing candidate books from R142–R143, and payout/finality ambiguity from R141/R144 still require explicit treatment after release. Do not run the original graders blindly or write into earlier frozen directories.

## Scoreboard and parlay readiness

| Sport / market | Newly eligible settled contracts | Model / Kalshi ask log loss, Brier and calibration | Paper ROI at ask plus fee / +1¢ |
|---|---:|---|---|
| NBA points, R137/R138/R140 | 0 | Unknown; outcomes remain sealed | Unknown / unknown |
| NBA other props and game lines | Not assessed | Unknown | Unknown |
| Other sports and market types | Not assessed | Unknown | Unknown |

R140 has two planned statistical tests, **0 run**; no BH/BY adjustment is calculable. No new model 75–<85% or 85–<95% rows were graded. Previously exposed references are not validation of these studies: selected mixed-sport Nov 13–15, n=473, model/ask log loss **0.375 / 0.313**, hit/model/ask **89.6% / 79.8% / 90.6%**; older lane NBA benchmark, ask/model Brier **0.18101 / 0.1872**, blend weight approximately zero. Their samples must not be pooled with one another or with these frozen studies.

Round-built ≥750x paper constructions / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, calibrated joint probability, actual payout and fill haircut are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before costs; no validated joint estimate exists for comparison. No 99%-versus-50% executable gap was established.

**Next round:** once the original Dec 2 10 AM PT clock and all finality gates have passed, retain independently authenticated native receipts, verify game/player/market identity and contract terms, preserve ambiguous settlements separately, and score each original cohort without modifying it. Disclose the missing-book selection ambiguity and baseline-versus-mixture blend labels. Apply only the inference permitted by each original protocol; do not claim game-cluster precision from one or three games. Continue closure first until a new cohort is allowed; then preregister a fresh multi-date, sized-ask, two-sided NBA test with contemporaneous availability and the complete multiplicity family.

Potential future OPEN claim, not a new preregistration or measured result: a simultaneous teammate return can shift a scorer's minutes and shot rate in opposite directions, so a minutes-only correction may improve or worsen point-ladder calibration. Falsify either direction in an independently frozen forward study with timestamped lineup status, explicit two-component forecasts, fixed date splits, game-clustered comparisons and actual side asks, fees and +1¢ stress.

Paper only; no bets, orders, RFQs, tickets, push or protected-service changes. The [read manifest](read_manifest.json) fingerprints 761 prior main-loop report byte streams; that mechanical read is not a substantive individual review of every report.
