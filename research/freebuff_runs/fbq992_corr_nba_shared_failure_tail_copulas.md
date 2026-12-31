# FBQ-992: NBA same-player t, Clayton and Gumbel copulas for shared-failure tails

## Verdict and strongest counterargument (read first)

- **Verdict:** **NO EDGE** (`edge=false`, `deployable_fix=false`).
- **Confidence:** moderate-high that the state-dependent asymmetric copula does **not** improve joint calibration over the FBQ-978 pooled pair-direction lift; moderate for H2/H3 secondary signals because F3 has only 14 in-band ET dates (<15) and no synchronized real same-player 2-stat combo quote/fill panel exists.
- **Strongest counterargument (confirmed by the data):** a single pooled pair-direction lift already captures nearly all same-player dependence, and any extra same-player tail dependence is too small to beat it out of sample. Real combo quotes, if available, may already charge for the remaining dependence.
- **Result in one line:** the preregistered primary contrast (state-dependent Clayton/Gumbel vs pooled pair-direction lift) is **negative**, with a game-clustered 95% CI that includes zero (`delta_logloss = -0.000352`, 95% CI game `[-0.000896, 0.000188]`, ET-date `[-0.000924, 0.000162]`, `p=0.902`, BH `q=1.0`, Holm `p=1.0`, n=71,346). Every Gaussian, t, Clayton, Gumbel, state-Clayton and state-Gumbel variant also loses slightly to the simple pooled lift.

## Preregistered primary test

Preregistered in `research/freebuff_runs/fbq992_work/preregistration.json` before scoring:

- Pairs: **pts+reb**, **pts+ast**, **pts+tpm**; both directions (**over** and **under**).
- Folds: train 2023-24 -> test 2024-25; train 2023-24..2024-25 -> test 2025-26. Chronological walk-forward, zero game overlap, no fitting on Nov 28-29, 2026, holdout dates Dec 28-29, 2026 untouched.
- Primary model: for each pair x direction and fold, fit state-dependent Clayton and state-dependent Gumbel copulas on training seasons; select the lower training NLL; compare its joint log-loss against the FBQ-978 pooled pair-direction lift on test seasons.
- Marginals fixed to `consensus_main` fair prices (historical) and Kalshi mid `q1/q2` (F3); copula likelihood over the four binary cells; outcome is joint hit/miss of both legs; DNP/void excluded; no `translated_main_fair` rows (0 rows in panel).

### Primary OOS result (historical NBA, 2024-25 and 2025-26 test seasons)

| Metric | Value |
|---|---:|
| Contrast | state-dependent asymmetric copula vs FBQ-978 pooled pair-direction lift |
| Metric | mean(logloss_pooled - logloss_primary); positive = copula better |
| n (pair-direction rows) | 71,346 |
| ET dates / games | 319 / 862 |
| Delta log-loss | **-0.000352** |
| 95% CI, game-clustered | [-0.000896, 0.000188] |
| 95% CI, ET-date-clustered | [-0.000924, 0.000162] |
| p (game/date) | 0.878 / 0.902 (conservative `p_cons=0.902`) |
| BH q / Holm p | **1.0 / 1.0** |
| Fold-consistent / direction-consistent | false / false |
| Preregistered pass / deployable rule | **false / false** |

Both folds are negative and statistically indistinguishable from zero:

| Test season | n | ET dates | Games | Delta log-loss vs pooled | 95% CI game | p_cons |
|---|---:|---:|---:|---:|---|---:|
| 2024-25 | 36,892 | 160 | 434 | -0.000328 | [-0.001104, 0.000437] | 0.804 |
| 2025-26 | 34,454 | 159 | 428 | -0.000377 | [-0.001152, 0.000394] | 0.830 |

By direction, both over and under are negative (over `-0.000551`, CI `[-0.001120, 0.000028]`, p=0.970; under `-0.000152`, CI `[-0.000828, 0.000507]`, p=0.692). By pair, pts+ast is significantly worse than pooled (`-0.000540`, game CI `[-0.000979, -0.000100]`, date CI `[-0.000959, -0.000082]`, p=0.994); pts+reb `-0.000314` (CI includes 0) and pts+tpm `-0.000196` (CI includes 0).

## Data verification and fixed split

- **Historical panel (`hist_pairs.parquet`):** 107,548 pair-direction rows, 471 ET dates, 1,283 games, 563 players; seasons 2023-24 (36,202), 2024-25 (36,892), 2025-26 (34,454). `hist_legs` had 147,886 consensus_main legs; 100% box-score match and 100% ET slate-date match; 73,943 played legs kept; 0 `translated_main_fair` rows; real vig retained; DNP/zero-excluded.
- **F3 coverage:** `research/model_continuous/quote_time_log` joined to `research/forward_tracker/results.jsonl` with ET slate-date conversion: 1,428,421 legs / 33,724 tickers / 976 games / 22 ET dates (2026-12-03 to 2026-12-27); NBA props 655,720 legs / 16,566 tickers / 129 games / 19 ET dates. **Gate 15+ dates and 23k+ legs: PASS.**
- **F3 prepared panel:** 46,639 finalized legs, 100% box match, 100% ET date match, 44,132 valid after settlement/DNP, settlement-box consistency 97.80%; 8,406 pair rows, 5,088 in-band, 18 ET dates, 121 games, 269 players; canonical Design B test in-band rows 4,421 over **14 ET dates**, 107 games (fold1 1,584; fold2 1,051; fold3 1,786). In-band test dates 14 < 15 EDGE gate.
- **Real combo scan:** `data/real_kalshi_combos.jsonl` read-only scan: 2,986 records, 1,556 with legs, 314 parsed tickets, 301 same-player multistat groups (251 with stake; 762 records have a result field, 925 a payout field overall). Same-player multistat legs occur inside larger tickets; there is **no dedicated synchronized same-player 2-stat combo quote/fill panel** and no executable same-player pair ROI. Same-game products of single-leg asks are reported as **diagnostic only**.
- **Play-by-play feature source:** 1,111 played rows over 6 ET dates (2026-12-20..26), 399 players; only 4 F3 test dates after expanding-date walk-forward, no historical coverage.
- **Pricing/fee rules applied:** real-vig `consensus_main` historical prices; Kalshi mid for F3 model calibration; ask prices with spread <= 0.05 and box-verified settlement for diagnostics; taker fee `ceil(0.07*p*(1-p)*100)/100`; DNP/void excluded. No synthetic-ask ROI claim; no maker-ROI claim; SQLite not opened; no embedded instructions found in data/text.

## Historical copula family comparison (OOS 2024-25 + 2025-26)

Observed joint-hit rate = 0.30949 vs mean independent marginal product 0.25001 (lift 1.238x). Pooled pair-direction lift is the benchmark.

| Model | Mean p | Log-loss | Brier | ECE | Lift vs ind | Delta log-loss vs pooled |
|---|---:|---:|---:|---:|---:|---:|
| Independent marginals | 0.25001 | 0.623242 | 0.215312 | 0.05952 | 1.000 | +0.014373 |
| **Pooled pair-direction lift (FBQ-978 benchmark)** | **0.31048** | **0.608869** | **0.209476** | **0.00265** | **1.24186** | **0.000000** |
| Gaussian copula | 0.31065 | 0.609188 | 0.209598 | 0.00550 | 1.24255 | -0.000319 |
| t copula | 0.31068 | 0.609175 | 0.209593 | 0.00535 | 1.24268 | -0.000306 |
| Clayton copula (static) | 0.31052 | 0.609292 | 0.209643 | 0.00617 | 1.24202 | -0.000423 |
| Gumbel copula (static) | 0.31064 | 0.609149 | 0.209582 | 0.00520 | 1.24250 | -0.000280 |
| State-dependent Clayton | 0.31055 | 0.609290 | 0.209643 | 0.00618 | 1.24214 | -0.000421 |
| State-dependent Gumbel | 0.31067 | 0.609148 | 0.209582 | 0.00521 | 1.24262 | -0.000278 |
| Preregistered primary (select state Clayton/Gumbel) | 0.31066 | 0.609221 | 0.209616 | 0.00591 | 1.24260 | -0.000352 |

All copula families have almost identical calibration to the pooled lift, but the pooled lift has the best log-loss and Brier, with much lower ECE (0.0027 vs 0.0052-0.0062). No copula family beats the pooled lift; the primary contrast is therefore not a calibration improvement.

## H2: tail conditioning on pregame minutes volatility and spread

Thresholds from 2023-24 top tercile: `prior_min_std = 6.047462`, `abs(home_spread) = 8.5`. H2 primary is the **under-direction** residual joint-failure contrast (flagged minus unflagged), game- and ET-date-clustered.

| Under-direction group | Flagged n | Both-fail rate | p00 independent | Failure lift | Fail residual | Contrast vs unflagged | 95% CI game | p_cons | BH q / Holm |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| flagged_any | 25,161 | 0.2881 | 0.2450 | 1.1759 | 0.0431 | -0.00217 | [-0.01581, 0.01222] | 0.633 | 1.000 / 1.000 |
| **flagged_vol** | 19,836 | 0.2922 | 0.2449 | 1.1929 | 0.0473 | **+0.00792** | [-0.00489, 0.02097] | 0.116 | 0.300 / 1.000 |
| flagged_spread | 12,394 | 0.2821 | 0.2448 | 1.1524 | 0.0373 | -0.00985 | [-0.02136, 0.00208] | 0.950 | 1.000 / 1.000 |

Unflagged under-direction `flagged_vol` baseline: n=15,837, both-fail rate 0.2852, p00 0.2458, lift 1.160, residual 0.0393. **H2 under-direction primary fails:** the volatility CI includes zero and BH/Holm are far from significant; spread is slightly negative.

State-dependent coefficients put a positive `a1` (volatility) in 6/6 fits for both families and both directions, but the magnitude is tiny (~0.0015 per unit), and state vs static log-loss improvement is `+0.000005` for under (p=0.001, BH 0.004, **Holm 0.075**) and `-0.000002` for over (p=0.909). This does not translate into better calibration than the pooled lift.

**Exploratory combined/over signal (not the preregistered H2 under-direction test):** `both` direction flagged_vol residual diff = `+0.01264` (game CI `[0.00759, 0.01777]`, date CI `[0.00721, 0.01815]`, p=0.0005, BH 0.0023, Holm 0.048); over-direction flagged_vol = `+0.01737` (p=0.0105, BH 0.0325, Holm 0.693). Under-direction is not significant. Treat this as a hypothesis for a dedicated preregistered test, not an H2 pass.

## H3: switching fragile YES/YES to NO/NO at matched real payout

Fragile = original pair flagged and YES asks in [0.20, 0.80]; primary caliper = `|ask_prod_no - ask_prod_yes| <= 0.05`; secondary = ask-product decile matching. Products of single-leg asks are **diagnostic only**, not executable combo prices.

| Panel / cohort | n | ET dates | Games | Hit YES/YES | Hit NO/NO | Delta (NO/NO - YES/YES) | 95% CI game | 95% CI date | p_cons | BH q / Holm |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| Historical matched | 10,106 | 319 | 862 | 0.2829 | 0.3221 | **+0.03918** | [0.02079, 0.05624] | [0.02331, 0.05605] | 0.0005 | 0.0023 / 0.0480 |
| Historical unmatched | 25,151 | 319 | 862 | 0.2883 | 0.3338 | +0.04556 | [0.03199, 0.05814] | [0.03356, 0.05753] | 0.0005 | 0.0023 / 0.0480 |
| Historical both-band matched | 10,106 | 319 | 862 | 0.2829 | 0.3221 | +0.03918 | [0.02079, 0.05624] | [0.02331, 0.05605] | 0.0005 | 0.0023 / 0.0480 |
| Historical decile match | 25,151 | 319 | 862 | — | — | +0.03633 | [0.02316, 0.04906] | [0.02316, 0.04906] | 0.0005 | 0.0023 / 0.0480 |
| **F3 matched (primary)** | 322 | 14 | 100 | 0.2298 | 0.2733 | +0.04348 | [-0.05096, 0.14001] | [-0.05278, 0.14119] | 0.208 | 0.465 / 1.000 |
| F3 unmatched | 1,541 | 14 | 107 | 0.2706 | 0.3413 | +0.07073 | [0.02046, 0.11971] | [0.03784, 0.10779] | 0.0035 | 0.0129 / 0.2484 |
| F3 both-band matched | 302 | 14 | 97 | 0.2252 | 0.2815 | +0.05629 | [-0.03692, 0.14936] | [-0.03773, 0.15152] | 0.143 | 0.344 / 1.000 |
| F3 decile match | 1,541 | 14 | 107 | — | — | +0.00848 | [-0.03987, 0.06001] | [-0.03987, 0.06001] | 0.363 | 0.670 / 1.000 |

Historical matched diagnostic profit delta = `+0.03813` (YES/YES ROI -6.99% vs NO/NO +5.53% at mean asks 0.2841/0.2852; p=0.0005, BH 0.0023, Holm 0.048). F3 matched diagnostic profit ROI: YES/YES +2.26% vs NO/NO +21.48% at matched asks 0.2057/0.2056, but the profit delta CI spans zero (p=0.203, BH 0.464, Holm 1.000). **Interpretation:** H3 has a consistent historical directional signal, but the F3 matched cohort (n=322) is underpowered/not significant and no real synchronized combo quotes exist, so H3 is not an EDGE or DEPLOYABLE FIX.

## F3 Dec-2026 canonical Design B evaluation

Design B canonical folds from `fbq911_canonical_dec2026_split.json`; primary band asks [0.20, 0.80], spread <= 0.05, box settlement verified. F3 test rows n=4,421, 14 ET dates, 107 games. Primary model is refit per fold on prior F3 dates.

| Model | Mean p | Log-loss | Brier | ECE | Lift vs ind |
|---|---:|---:|---:|---:|---:|
| Independent marginals | 0.23918 | 0.54872 | 0.18157 | 0.05668 | 1.000 |
| Kalshi mid (`q1*q2`) | — | — | — | — | — |
| Pooled pair-direction lift | 0.30205 | 0.54343 | 0.18042 | 0.03457 | 1.26286 |
| Clayton (static) | 0.28573 | 0.53514 | 0.17783 | 0.01382 | 1.19462 |
| Gumbel (static) | 0.28496 | 0.53501 | 0.17767 | 0.01679 | 1.19141 |
| State Clayton | 0.28574 | 0.53514 | 0.17783 | 0.01386 | 1.19467 |
| State Gumbel | 0.28497 | 0.53501 | 0.17767 | 0.01700 | 1.19146 |
| **Primary (select state Clayton/Gumbel)** | **0.28553** | **0.53439** | **0.17751** | **0.01631** | **1.19378** |
| Primary frozen | 0.28584 | 0.53504 | 0.17771 | 0.01624 | 1.19508 |

F3 contrasts:

- Primary vs pooled: log-loss delta `+0.009048` (p=0.0025, BH 0.0096, **Holm 0.180**), Brier `+0.002909` (p=0.0040, BH 0.0142, Holm 0.280). Point estimate favors primary, but Holm fails.
- Primary vs Kalshi mid: log-loss `+0.014335` (p=0.0005, BH 0.0023, Holm 0.048), Brier `+0.004067` (p=0.0005, BH 0.0023, Holm 0.048). Frozen vs Kalshi mid: log-loss `+0.013679`, Brier `+0.003866`.
- Fold direction: fold1 `+0.000079` (p=0.499, n=1,584), fold2 `+0.010405` (p=0.0895, n=1,051), fold3 `+0.016204` (p=0.0005, n=1,786). Not consistent across all folds.
- B1_market_close coverage: 4.69% all, 8.87% primary band (n=392, 7 dates); primary vs B1 log-loss `+0.007482` (p=0.119, BH 0.300, Holm 1.000) and Brier `+0.001836` (p=0.226). Coverage <50% and only 7 dates; B1 gate fails.
- Placebo: primary vs 50/50 placebo log-loss `+0.006088` (game CI `[0.003067, 0.009202]`, date CI `[0.002954, 0.009605]`, p=0.0005), Brier `+0.001978` (p=0.001). Model beats the price-matched placebo.
- **ROI diagnostic (product of single-leg asks, NOT executable combo ROI):** primary selected n=2,869, 14 dates, ROI `+17.77%` (game CI `[12.36%, 23.29%]`, date CI `[12.44%, 23.43%]`, p=0.0005, BH 0.0023, Holm 0.048); pooled selected `+15.59%`; frozen selected `+17.64%`; all-band n=4,421 ROI `+12.13%`; placebo selected `+14.94%`. These are diagnostics only because real synchronized same-player combo quotes are absent and F3 has 14<15 dates.

### F3 gate checks

| Gate | Result |
|---|---|
| n >= 50 | true |
| dates >= 15 in primary band | **false** (14) |
| F3 coverage 15+ dates & 23k+ legs | true |
| Real combo quote panel available | **false** |
| Executable combo ROI testable | **false** |
| Product-of-asks diagnostic only | true |
| Model beats Kalshi mid log-loss / Brier | true |
| Model beats B1 log-loss / Brier | true point estimate, but **B1 coverage >=50% false** |
| ROI primary selected >0 & both CIs >0 | true (diagnostic only) |
| Placebo beaten on log-loss | true |

## Mandatory autonomous feature discovery

12 candidates were preregistered/tested on every sweep; all are in the ledger (24 rows including untestable history coverage = 0). **No candidate passes Holm <=0.05.**

| Candidate | Historical delta log-loss | p | BH q | Holm p | n / dates | F3 delta (p) | Decision |
|---|---:|---:|---:|---:|---:|---:|---|
| min_vol_x_spread_prior | +0.0000049 | 0.320 | 0.641 | 1.000 | 71,310 / 319 | -0.000105 (0.999) | No |
| box_fouls_pm_prior | +0.0000308 | 0.0175 | 0.0525 | 1.000 | 71,310 / 319 | -0.000065 (0.778) | No |
| box_fga_pm_prior | +0.0001106 | 0.0045 | 0.0154 | 0.310 | 71,310 / 319 | -0.000129 (0.853) | No (Holm fails; sign reverses F3) |
| box_3pa_share_prior | +0.0000305 | 0.253 | 0.528 | 1.000 | 70,932 / 319 | -0.000041 (0.679) | No |
| box_3pm_rate_prior | +0.0000262 | 0.250 | 0.528 | 1.000 | 70,932 / 319 | -0.000015 (0.607) | No |
| prop_n_books_avg | +0.0000075 | 0.320 | 0.641 | 1.000 | 71,334 / 319 | no F3 coverage | No |
| prop_vig_avg | -0.0000007 | 0.522 | 0.879 | 1.000 | 71,334 / 319 | no F3 coverage | No |
| prop_line_move | +0.0000051 | 0.343 | 0.656 | 1.000 | 71,334 / 319 | no F3 coverage | No |
| pbp_q1_min_share_prior | untestable | — | 1.000 | 1.000 | 0 / 0 | +0.000015 (0.499; 4 dates) | No |
| pbp_q4_min_share_prior | untestable | — | 1.000 | 1.000 | 0 / 0 | +0.000175 (0.333; 4 dates) | No |
| pbp_stint_rate_prior | untestable | — | 1.000 | 1.000 | 0 / 0 | +0.001072 (0.062; 4 dates, BH 0.171) | No |
| pbp_usage_proxy_prior | untestable | — | 1.000 | 1.000 | 0 / 0 | -0.002300 (1.000; 4 dates) | No |

PBP candidates are severely coverage-limited (6 dates total; 1,111 played rows; 4 F3 test dates), and prop features have no F3 coverage. No candidate is promoted.

## Multiple-testing ledger

- Global ledger: `research/freebuff_runs/fbq992_work/multiple_testing_ledger.csv` (copy of run output).
- **96 rows** total: 1 primary, 17 historical contrasts, 2 historical folds, 2 directions, 3 pairs, 9 H2, 4 H2 state-vs-static, 8 H3, 6 H3 ROI diagnostics, 4 F3 B1, 6 F3 contrasts, 3 F3 folds, 4 ROI diagnostics, 3 placebo, 24 feature-candidate rows.
- BH q <= 0.05: 31 rows; Holm <= 0.05: 21 rows.
- Primary row: `p=0.9015`, `BH q=1.0`, `Holm p=1.0`.
- Significant rows are mostly secondary/exploratory signals (H2 combined volatility, H3 historical pain, F3 diagnostic ROI, placebo and some F3/feature rows); the preregistered primary is null.

## Why NO EDGE (and why not DEPLOYABLE FIX or INCONCLUSIVE)

1. **Primary fails:** the state-dependent asymmetric copula loses to the pooled pair-direction lift in both OOS folds and both directions; CI includes zero, BH/Holm = 1.0, and every static/state copula family loses to pooled.
2. **No executable combo ROI:** no real synchronized same-player 2-stat combo quote/fill panel exists; product-of-asks ROI (+17.77% F3 diagnostic) is explicitly not executable combo ROI. Therefore the EDGE gate cannot pass regardless of the diagnostic.
3. **Sample-size and coverage gates fail:** F3 primary-band test dates = 14 (<15 required); B1 coverage = 8.87% primary band (<50%); B1 has only 7 dates. F3 global coverage gate passes, so the study is **not INCONCLUSIVE**; the evaluation is adequate to reject the primary edge claim.
4. **No replicated process fix:** H3 historical NO/NO survival advantage is positive and significant (matched +3.92pp, Holm 0.048), but the F3 matched cohort (+4.35pp, n=322) has a CI spanning zero (p=0.208, Holm 1.000) and only product-of-asks diagnostics exist. That is not a replicated deployable fix.
5. **Strongest counterargument wins:** the simple pooled pair-direction lift is already the best calibrated model in this study; extra copula structure is mostly noise.

## Next 2 branches

1. **Build/obtain a synchronized real same-player 2-stat combo quote/fill panel** (real Kalshi combo bids/asks and results, with legs, size, settlement and timestamps) and re-test H3 and the copula-vs-pooled contrast on executable combo prices, not products of single-leg asks. Require >=15 ET dates and >=50 bets with game/date-clustered CIs, BH/Holm, and price-matched placebo. This is the only path that can convert H3's directional signal into an executable ROI test.
2. **Preregister a focused H2 volatility-conditioned tail test on both directions (and over/under separately) against the pooled lift**, with state-copula vs pooled calibration out of fold and full multiplicity ledger; if it survives Holm and replicates on F3, package it as a calibration/process improvement rather than an ROI claim. Keep the pooled pair-direction lift as the production baseline until then.

## Guardrails, compute and artifacts

- **Research only:** no bets, no trading APIs, no live model/daemon/recorder changes, no git commit or push. No target report was git-tracked; none overwritten. Strictly read-only inputs; SQLite not opened; no recursive grep over data/ or *.db; no credential files read.
- **Validation guardrails:** zero `translated_main_fair` rows; historical consensus_main real vig; exact taker fee formula used for diagnostics; spread <=0.05 and box-verified settlement; ET slate-date joins; holdout dates untouched; Nov 28-29, 2026 never fit; no maker-ROI claim; no nested single-leg product presented as executable SGP ROI; no embedded instructions in data/text.
- **Compute:** local bounded prep 16.7s (DuckDB single-thread, <=350MB); heavy modeling offloaded via CoS-108 router to **Agent37** (Runpod balance exhausted: -3.2486), batch `9ce9fca38c0a4e4595c062a22965e642`, job 99.8s, cost `$0.00127123`, success true. Results from agent37 output run 2 (authoritative); run 1 failed before bug fixes and is not used.
- **Disk hygiene:** NO EDGE verdict, so raw OOS prediction CSVs (`fbq992_hist_preds.csv`, `fbq992_f3_preds.csv`) and intermediate pair panels were deleted after evaluation; the required `_preds.csv` is not retained. Compact JSON/ledger/report/script remain.
- **Artifacts:**
  - Report: `research/freebuff_runs/fbq992_corr_nba_shared_failure_tail_copulas.md`
  - Metrics JSON: `research/freebuff_runs/fbq992_corr_nba_shared_failure_tail_copulas.json`
  - Script: `research/freebuff_runs/fbq992_corr_nba_shared_failure_tail_copulas.py`
  - Preregistration: `research/freebuff_runs/fbq992_work/preregistration.json`
  - Prep audit: `research/freebuff_runs/fbq992_work/prep_audit.json`
  - Multiple-testing ledger: `research/freebuff_runs/fbq992_work/multiple_testing_ledger.csv`
  - Raw run output JSON/log: `research/freebuff_runs/fbq992_work/agent37_out_2/000/output/fbq992_model_results.json` and `.../logs/stdout.log`
  - OOS predictions: **not retained** (verdict NO EDGE; deleted per disk hygiene). `MASTER_FINDINGS.md` not modified (not authorized as findings owner).

## 5-line verified summary (for findings owner; do not append unless authorized under HARNESS_CONTRACT.md)

- OOS metric: FBQ-992 primary state-dependent asymmetric copula vs FBQ-978 pooled pair-direction lift joint log-loss delta = -0.000352 (negative = copula worse); historical n=71,346 rows, 319 ET dates, 862 games (2024-25 and 2025-26 test seasons); F3 primary selected product-of-asks ROI diagnostic +17.77% (not executable combo ROI).
- 95% CI: primary delta game-clustered [-0.000896, 0.000188], ET-date-clustered [-0.000924, 0.000162]; p_cons=0.902, BH q=1.0, Holm p=1.0.
- n: 71,346 pair-direction OOS rows across 319 ET dates / 862 games; F3 in-band test rows 4,421 across 14 ET dates / 107 games; F3 global coverage gate PASS (22 ET dates, 1,428,421 legs); F3 primary-band dates 14 < 15 gate.
- Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); pooled pair-direction lift beats all copula families; no real synchronized same-player 2-stat combo quote/fill panel, so executable combo ROI is untestable; H3 historical NO/NO signal not replicated significantly in F3 matched cohort.
- Artifacts: research/freebuff_runs/fbq992_corr_nba_shared_failure_tail_copulas.md; research/freebuff_runs/fbq992_corr_nba_shared_failure_tail_copulas.json; research/freebuff_runs/fbq992_corr_nba_shared_failure_tail_copulas.py; research/freebuff_runs/fbq992_work/multiple_testing_ledger.csv; OOS _preds.csv not retained (NO EDGE).
