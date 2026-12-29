# Round 27798 — college player minutes trend

## Head-coach review

R27797 improved log loss but worsened Brier on exposed appearances, without prices or lineup verification. Earlier rounds also wasted time on repeated gate checks, reused historical samples and weak controls. Those are model diagnostics, not proof of betting value. A substantive individual critique of every preceding round remains unfinished. The [preregistration](PREREG.md) considered six ideas and fixed one implementation of backlog B-FORM-02: recent minutes trend as a role signal.

## Registered historical comparison

The protocol and planned look were committed as `a881259f8` before this analysis loaded outcomes. For each recorded player appearance, both models use up to ten strictly earlier appearances, at least seven, and the same normal-distribution scale, the sample standard deviation floored at four minutes. The baseline mean is the prior mean. The candidate adds half the difference between the latest three-appearance mean and the mean of the other four to seven prior appearances. The size of that adjustment was fixed, not fit. Same-date appearances were excluded as ambiguous; earlier dates in the evaluation seasons can inform later forecasts.

The 2025–26 encoded-season evaluation comprises **216,161 appearances, 12,587 games and 6,735 players**. Input hashes and counts match R27797; this is the **second sample look of three**, and the first identified look on this feature family. There were 799,664 source rows, 296,929 invalid or ineligible rows, 42 removed for duplicate player/date and 286,532 history or insufficient-history rows. These archives and outcomes were previously exposed. The comparison is chronological and out-of-fit, not a blindly held-out independent test.

| Minutes threshold | Metric | Baseline | Trend | Trend − baseline | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 20+ | Brier | 0.142539 | 0.133521 | −0.009018 | [−0.009484, −0.008540] | 0.000800 |
| 20+ | Log loss | 0.467425 | 0.444014 | −0.023411 | [−0.024768, −0.022049] | 0.000800 |
| 30+ | Brier | 0.126678 | 0.122061 | −0.004617 | [−0.005017, −0.004201] | 0.000800 |
| 30+ | Log loss | 0.400374 | 0.384936 | −0.015439 | [−0.016638, −0.014179] | 0.000800 |

Lower is better. All four improvements meet the preregistered Holm-adjusted criterion. The intervals are unadjusted percentiles from 5,000 whole-game bootstrap samples; p-values are centered-bootstrap and Holm-adjusted over these four comparisons. Game clustering does not separately account for repeated players, shared dates or uncertainty in the estimated player distributions, and Holm does not account for the wider adaptive research program. This tests a particular static-mean baseline, not the best possible minutes model.

At 20 minutes, candidate mean probability was **54.21%**, against **56.96%** observed; its 70–90% band averaged **80.79%** versus **81.97%** hits, n=34,367. At 30 minutes, candidate mean probability was **23.00%** against **26.09%** observed; its 70–90% band averaged **79.49%** versus **76.02%** hits, n=15,025. These selected, correlated observations are descriptive. The forecast conditions on a recorded appearance; prospective lineup eligibility, corrections, availability, market contract definitions and voids are unverified.

## Economics, verification and custody

No timestamp-matched Kalshi prices, fees or fills were joined. Market log loss, paper ROI and executable value are unknown. **No promotion or live wiring.** No 750x+ priced paper ticket or hit was produced; joint probability and fill-adjusted EV are unknown. Before costs, fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x.

Two synthetic tests passed for strictly prior history, exact trend weighting, probability bounds, Holm adjustment and whole-game bootstrap output. [Study code](study.py) checks the committed registration, matches all four source hashes and cohort counts to R27797, and refuses a second score. [Results](results.json) and the scored ledger record preserve the outcome. The shared scoreboard is updated alongside a [scoped copy](SCOREBOARD_ENTRY.md).

The existing as-of A1/A3/A4 coefficient preregistration remains unfit and unscored with its original 30-slate and coverage gates unchanged. No fwd_dec3 gate check, sealed outcome, live database, real-bet file, placement code or protected process was accessed. The requested broad regrade of settled legs was not performed in this single-item round. Free disk was approximately 3.6 GiB, below 25 GB; this round created no bulky derived artifacts to compress, and no other process's files were deleted or archived.
