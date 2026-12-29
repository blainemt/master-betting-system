# Head coach: stop calling a wait a drill

Round 162 wrote WAITING while the manager had explicitly identified exposed player-line fitting as scoreable. Subsequent R1208 scored a discontinuous cap, and the NFL props lane scored an ask blend on the same rows. Neither was fresh OOS evidence or a promotion. This round scores a distinct continuous, monotone raw-probability shrink on that existing frozen sample. It is the same evidence base, not an additional 215 independent observations.

## Verdict: NOT_GO — the 90% floor remains too high

The [protocol](PREREG.md) was committed as `3a0254fa7` before scoring. On November 21–24, 381 high-band sides from 53 ticker-derived event-day keys across four dates fitted a slope of **0.000** in `f(p) = 0.90 + slope × (p − 0.90)` for raw p > 90%. The unchanged mapping applies below or at 90%. Thus every high-band prediction becomes 90%, the smallest value allowed by this continuous nondecreasing mapping while preserving the middle band. That mathematical constraint means it cannot correct an overconfident tail all the way below 90% without adjusting the lower band too.

November 25–27 is a later-date comparison, but all dates and outcomes were previously examined. It is **exposed**, not an untouched held-out or prospective OOS cohort. This fit did not beat the ask or incumbent on the primary population; do not change the model.

| Later-date raw band | Sides / proxy event-days / dates | Hits | Mean raw / candidate / ask | Brier raw / candidate / ask | Log loss raw / candidate / ask |
|---|---:|---:|---|---|---|
| >90% | 215 / 47 / 3 | 178 (82.79%) | 92.78% / 90.00% / 84.35% | .15792 / .14767 / .11959 | 1.07519 / .48349 / .39573 |
| 70–<80% | 1,175 / 49 / 3 | 877 (74.64%) | 75.10% / 75.10% / 76.17% | .18821 / .18821 / .17887 | .56343 / .56343 / .53942 |
| 80–90% inclusive | 1,097 / 49 / 3 | 915 (83.41%) | 84.51% / 84.51% / 83.39% | .13856 / .13856 / .13238 | .45024 / .45024 / .43126 |

On the high band, the incumbent `cal_prob` covered all 215 rows and achieved Brier **.11910**, log loss **.39269**, mean p **84.98%**. Its existing `MODEL_CAP=0.95` treats high raw forecasts as missing in applicable cells and falls back to ask; it is not a universal probability ceiling. It was left unchanged. Raw 1.0 forecasts are clipped to 1−10⁻⁶ for log loss, so a few wrong extreme forecasts strongly affect the raw score. Candidate hit minus p is **−7.21 percentage points**, game-key bootstrap 95% interval **[−15.99, +1.18] pp**.

Candidate minus ask log loss is **+0.08775**, game-key bootstrap 95% interval **[+0.00377, +0.22477]**; candidate minus raw is **−0.59170 [−1.71367, +0.00608]**. Date-bootstrap intervals are **[+0.02089, +0.15000]** and **[−1.25578, −0.01216]**, respectively, with just three dates; they are not reliable generalization intervals. The preregistered two-sided game-key sign-flip p is **0.03715** (local BY m=1). It is conditional on an exchangeability/symmetry assumption and proxy keys, does not account for earlier model searches or repeated use of these dates, and does not establish a new discovery.

## Sport, market and paper dollars

One hypothetical contract per high-band side, bought at its recorded ask plus a rounded-up `0.07 × ask × (1−ask)` fee proxy, produced **−$5.89 on $183.89**, ROI **−3.20%**. At ask +1¢, capped at 99¢ with recomputed fees, **−$7.97 on $185.97**, ROI **−4.29%**. No actual fills or realized P&L were established. The forecast adjustment does not change fixed-population dollars.

| Sport / player-prop markets | Sides / wins | Raw / candidate / ask log loss | Candidate / ask Brier | Candidate / ask mean p | Paper net / cost |
|---|---:|---|---|---|---|
| NBA, five prop types | 100 / 77 | 1.88717 / .61072 / .43214 | .19400 / .13596 | 90.00% / 81.92% | −$6.12 / $83.12 |
| NFL, four prop types | 42 / 32 | .63591 / .62851 / .57162 | .20048 / .18772 | 90.00% / 83.62% | −$3.70 / $35.70 |
| NHL, player points | 73 / 69 | .21562 / .22576 / .24467 | .05384 / .05796 | 90.00% / 88.10% | +$3.93 / $65.07 |

Individual prop-market breakdowns are in [results.json](results.json). Sport differences are descriptive after extensive prior search; they do not establish a subgroup edge. There are repeated thresholds, sides and players, ticker-derived game keys are not independently authenticated, and quote chronology, final settlement semantics, size and fills were not separately verified. These papers may overlap other tests and must not be summed as independent legs.

## Next drill and checks

No model was promoted. A future predeclared market-aware or whole-curve recalibration could preserve meaningful ladder ordering while adjusting the middle and tail jointly; test it only on a separately frozen, seal-disjoint, genuinely prospective cohort with authenticated exact-side asks, timestamps, depth, final settlement and fees. R1209–R1211 already scored exposed fatigue, streak and coaching proxies; their samples were tiny and no forward coefficient has been established. Score the December 2 college freeze only after its games reach finals and its own identity and applicable seal gates pass. First tip was scheduled for 8:00 AM PT, after this analysis.

Reproduce with `python3 -B research/codex_buckwild_2026-11-17/lanes/playbook_claims/round_163/score.py`. Input and parameter hashes are in the results. A separate check reconciled all band counts, raw/ask scores, fixed-set P&L and input hashes against R1208, derived the 90% Brier and log loss directly from the win count, and checked sport and market totals. This verifies arithmetic, not historical custody or execution.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets, and 0 new ticket hits**. A 750x/1000x gross payout breaks even at 0.1333%/0.1000% joint probability before costs. Actual ticket payout, joint calibration, day-wide counts and fill haircut are unknown. The request to individually critique every prior report and comprehensively read all research history was not completed. Paper only; no bets, orders, RFQs, tickets, protected-service edits or push.
