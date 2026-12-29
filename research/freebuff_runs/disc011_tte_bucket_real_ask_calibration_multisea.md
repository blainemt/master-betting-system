# DISC-011: Time-to-tip bucketed calibration of Kalshi sports legs against real asks, multi-season

**Verdict: NO EDGE**

The pre-registered pass condition fails in both the Dec-2026 real Kalshi ask panel and the multi-season real-vig consensus proxy. In the best-powered real-ask sample, the late-bucket calibration slope gap is **negative** (late slope is slightly closer to 1 than early slope), its date-clustered 95% CI includes 0, and BH-adjusted q is 0.294. TTE-bucket calibration adds no out-of-sample Brier/log-loss gain over a single global slope, and no bucket or calibrated-selection strategy survives taker fees or a 1c RFQ haircut. No live changes were made.

Source: `research/discovery/2026-12-28_discovery.md`; hypothesis URL https://arxiv.org/abs/2607.14430.
Study date: 2026-12-28. Research only. No SQLite/database was opened in this study; no orders or APIs were called; no git commit/push.

## 1. Pre-registered test and pass gate

- **Hypothesis:** Kalshi sports-leg calibration departs from its mid-life reference near tip-off. Legs priced in the final 60 minutes before first tip (TTE < 60 min) are mis-calibrated more than earlier legs, and this gap is larger for legs in multi-leg tickets.
- **Buckets (primary):** early > 180 min (target snapshot 360 min), mid 60-180 min (target 120 min), late < 60 min (target 30 min). One selected pre-tip snapshot per (ticker, side, bucket).
- **Price:** executable side ask from real Kalshi quotes (YES ask for side yes, NO ask for side no). Mid-price and yes-only side are sensitivity checks. No synthetic zero-vig `translated_main_fair` rows are used.
- **Calibration slope:** logistic model `logit(P(y=1)) = a_b + b_b * logit(p_ask)` with bucket-specific intercepts and slopes; `y` is the side outcome (1 = quoted side wins).
- **Gap definition:** signed gap `b_late - b_early` (literal pre-registered "late-bucket slope gap > 0"), plus the aligned miscalibration gap `|b_late - 1| - |b_early - 1|`. Mid contrasts are secondary.
- **Walk-forward:** strict chronological date blocks. F3 dev set starts with the first 5 ET dates; each next 4-date block is scored by models fitted only on earlier dates (5 folds, 17 held-out dates). Multi-season consensus uses full-season folds: train 2023-24 + 2024-25 -> test 2025-26; train 2023-24..2025-26 -> test 2026-27 (NHL only). No 2026-11-28/29 fitting or reporting.
- **Inference:** date-clustered percentile bootstrap (B = 1000, seed 20261228); two-sided bootstrap p; BH and Holm applied across bucket-gap tests; ROI uses the same date-cluster bootstrap.
- **ROI:** flat $1 per side at real ask; taker fee `ceil(0.07*p*(1-p)*100)/100`; RFQ haircut adds 0.01 to cost and subtracts 0.01 from net. Gross, after-fee, and after-fee+1c are reported.
- **Pass gate:** late-bucket signed slope gap > 0 with date-clustered 95% CI excluding 0 after BH across buckets, confirmed on multi-season strict walk-forward data, with fee/RFQ-haircut survival and no degradation versus the production baseline. Otherwise NO EDGE / INCONCLUSIVE.
- **Production baseline:** `parlay_calib_v1` (through 2026-10-20; Platt for 4 gate-passed NBA prop markets, raw otherwise), compared on the same OOS rows.

## 2. Data and coverage

### 2.1 Dec-2026 real Kalshi asks (F3, secondary forward sanity check)

Source: `research/model_continuous/quote_time_log/log/snap_*.parquet` (real Kalshi yes/no bids and asks, pregame, `ask_valid`) joined to `research/forward_tracker/results.jsonl` finalized yes/no outcomes. `slate_date` is derived from UTC `game_start_utc` converted to `America/New_York` (no raw UTC date slicing). Filters: bid > 0, 0 < ask < 1, ask-valid, spread <= 0.05, minutes-to-tip > 0. No Nov 28-29 rows exist in the window.

| Metric | Value |
|---|---:|
| Selected real-ask leg rows | 181,556 |
| Unique Kalshi tickers (legs) | 32,288 |
| ET slate dates | 22 (2026-12-03 to 2026-12-27) |
| Rows: early / mid / late | 58,677 / 60,422 / 62,457 |
| Tickers: early / mid / late | 29,589 / 30,324 / 31,300 |
| Sports | NBA 95,844; NCAAB 70,742; NHL 14,970 rows |
| OOS rows / tickers / held-out dates | 142,656 / 25,302 / 17 |

This clears the CoS-064 F3 gate (>=15 ET dates and >=23k real-ask legs). It is still one season (2026-27), because no timestamped Kalshi quote history exists for 2024-25 or 2025-26 (confirmed by DISC-001 and re-checked here).

### 2.2 Multi-season real-vig consensus proxy (primary multi-season window)

Source: `research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv` (read-only derived export from `data/odds_hist.db`; de-vigged multi-book consensus over probability, `n_books >= 2`, props across NBA/NFL/NHL). Same bucket thresholds; one selected snapshot per prop-line x bucket; over side only. The multi-snapshot odds history covers early TTE rows from 2024-25 onward; 2023-24 has late rows only (34,465), and the mid bucket is severely under-covered (589 rows total, <50 in each test season) and is excluded from confirmatory tests.

| Season | Early rows | Late rows | Mid rows (excluded) |
|---|---:|---:|---:|
| 2023-24 | 0 | 34,465 | 404 |
| 2024-25 | 1,094 | 32,445 | 148 |
| 2025-26 | 4,403 | 32,022 | 37 |
| 2026-27 (NHL only) | 632 | 3,509 | 0 |
| **OOS test seasons** | **5,035** (124 dates) | **35,531** (204 dates) | **0** |

Walk-forward folds: (0) train 2023-24 + 2024-25 -> test 2025-26 (NBA, NFL, NHL; 36,425 rows, 190 dates); (1) train 2023-24..2025-26 -> test 2026-27 (NHL; 4,141 rows, 14 dates). OOS total: 40,566 leg rows over 204 dates. The early bucket has only 5,035 OOS legs, so gap CIs are wide.

Note: real-vig consensus book prices are not executable Kalshi asks; this panel is used only for the multi-season calibration-slope test, not for ROI/EDGE claims.

## 3. Results — Dec-2026 real Kalshi asks (F3)

### 3.1 Calibration slopes and late-bucket gap tests (OOS held-out legs)

Logit slope estimates on real side ask (both sides; 142,656 OOS rows, 17 dates, 25,302 tickers; B = 1000 date-cluster bootstrap):

| Bucket | OOS rows | OOS dates | Mean TTE (min) | Mean ask | Hit rate | Calibration slope |
|---|---:|---:|---:|---:|---:|---:|
| early (>180m) | 46,788 | 17 | 368.5 | 0.5078 | 0.4977 | **1.0294** |
| mid (60-180m) | 47,219 | 15 | 112.0 | 0.5081 | 0.4992 | **1.0232** |
| late (<60m) | 48,649 | 15 | 22.6 | 0.5089 | 0.4993 | **1.0187** |

Slope gap family (signed and absolute miscalibration; BH and Holm over the 6 confirmatory tests):

| Test | Estimate | Date 95% CI | Two-sided p | BH q | Holm p |
|---|---:|---|---:|---:|---:|
| signed `b_late - b_early` | **-0.0107** | [-0.0220, +0.0023] | 0.0919 | **0.2937** | 0.5514 |
| abs `|b_late-1| - |b_early-1|` | **-0.0107** | [-0.0215, +0.0023] | 0.0979 | **0.2937** | 0.5514 |
| signed `b_mid - b_early` | -0.0062 | [-0.0178, +0.0060] | 0.3337 | 0.3377 | 1.0 |
| abs `|b_mid-1| - |b_early-1|` | -0.0062 | [-0.0178, +0.0061] | 0.3377 | 0.3377 | 1.0 |
| signed `b_late - b_mid` | -0.0045 | [-0.0121, +0.0033] | 0.2617 | 0.3377 | 1.0 |
| abs `|b_late-1| - |b_mid-1|` | -0.0045 | [-0.0120, +0.0033] | 0.2737 | 0.3377 | 1.0 |

- **Pass condition not met:** signed late-vs-early gap is negative, CI includes 0, BH q = 0.294. The one-sided bootstrap probability that the gap is > 0 is low (p_pos = 0.955 for the null direction).
- Mid-price sensitivity: slopes 1.0333 / 1.0269 / 1.0226 (early/mid/late); late-vs-early signed gap -0.0107, CI [-0.0217, +0.0022], BH q = 0.287. Same conclusion.
- Yes-only side sensitivity: slopes 1.0387 / 1.0313 / 1.0302; late-vs-early gap -0.0084, CI [-0.0187, +0.0035], BH q = 0.240. Same conclusion.
- All three slopes sit slightly **above 1** (mild underconfidence in ask prices), and the late bucket is slightly closer to 1 than the early bucket — opposite to the "late is more mis-calibrated" hypothesis.

Walk-forward training-fold slopes were stable near 1.006-1.022 across all 5 folds, with late >= early in 4 of 5 training folds (no large late deterioration).

### 3.2 OOS Brier / log-loss versus production baseline

| Predictor | Brier | Log-loss | n |
|---|---:|---:|---:|
| raw side ask | 0.128760 | 0.413885 | 142,656 |
| global calibration (ask) | 0.128676 | 0.413467 | 142,656 |
| bucket calibration (ask) | 0.128676 | 0.413468 | 142,656 |
| production map on ask | 0.128841 | 0.414490 | 142,656 |
| mid raw | 0.128640 | 0.413172 | 142,656 |
| global calibration (mid) | 0.128609 | 0.413065 | 142,656 |
| bucket calibration (mid) | 0.128610 | 0.413067 | 142,656 |

Key date-clustered deltas (negative = first better):

| Comparison | Metric | Estimate | Date 95% CI | p |
|---|---|---:|---|---:|
| bucket - raw (ask) | Brier | -0.000084 | [-0.000109, -0.000061] | 0.002 |
| bucket - raw (ask) | log-loss | -0.000417 | [-0.000506, -0.000340] | 0.002 |
| **bucket - global (ask)** | **Brier** | **0.000000** | **[-0.000000, +0.000001]** | **0.160** |
| **bucket - global (ask)** | **log-loss** | **+0.000001** | **[-0.000003, +0.000003]** | **0.659** |
| bucket - production (ask) | Brier | -0.000165 | [-0.000297, -0.000026] | 0.014 |
| bucket - production (ask) | log-loss | -0.001023 | [-0.001642, -0.000424] | 0.002 |
| production - raw (ask) | Brier | +0.000081 | [-0.000061, +0.000215] | 0.282 |
| production - raw (ask) | log-loss | +0.000605 | [+0.000005, +0.001273] | 0.052 |
| bucket - raw (mid) | Brier | -0.000030 | [-0.000063, +0.000002] | 0.066 |
| bucket - raw (mid) | log-loss | -0.000105 | [-0.000227, -0.000004] | 0.046 |

- A single **global** calibration slope already captures the entire Brier/log-loss gain versus raw ask; bucket-specific TTE calibration adds nothing (bucket - global ≈ 0, p >= 0.16).
- The production map is not better than raw ask on real Kalshi asks in this window (Brier +0.000081, log-loss +0.000605; both CIs include 0 or are borderline worse). It is also worse than the simple global/bucket slope model. The map was fitted on consensus market probabilities through 2026-10-20 and only 4 NBA prop markets pass its gate; applying it to Kalshi side asks is a mismatch, but that is a separate production-calibration question, not a TTE fix.

### 3.3 Fee-adjusted ROI per bucket (real asks, flat $1, date-cluster 95% CI)

All selected OOS legs (both sides; negative because of vig + fee):

| Bucket | n | Dates | Gross ROI | After taker fee | After fee + 1c RFQ haircut | Fee CI (95%) |
|---|---:|---:|---:|---:|---:|---|
| early | 46,788 | 17 | -1.99% | **-4.69%** | **-6.49%** | [-4.86%, -4.57%] |
| mid | 47,219 | 15 | -1.75% | **-4.44%** | **-6.24%** | [-4.52%, -4.35%] |
| late | 48,649 | 15 | -1.88% | **-4.55%** | **-6.34%** | [-4.63%, -4.46%] |
| ALL | 142,656 | 17 | -1.87% | **-4.56%** | -6.36% | [-4.64%, -4.49%] |

Calibrated edge selection (`p_model - ask - fee > 0`): **0 legs** in every bucket, both at 0 and after a 1c haircut. Selecting on raw positive edge (`p_bucket > ask`, before fee) gives early n = 644, gross -0.94%, after fee -1.93% (95% CI [-3.54%, -0.70%]), after fee+1c -2.91%; mid n = 91, gross -2.32%, after fee -3.30% (CI [-7.89%, 0.00%]), after fee+1c -4.25%; late n = 0. Production-map raw-edge selection has 13,332-13,914 legs per bucket and after-fee ROI -1.68% to -2.24% (-2.84% to -3.38% after the 1c haircut). **No bucket has a positive fee-adjusted or haircut-surviving ROI.**

### 3.4 Multi-leg ticket (leg-count) analysis

Ticket leg counts come from legs lists in `data/real_kalshi_combos.jsonl` matched by Kalshi ticker. Covered OOS subset: 12,808 leg rows, 2,159 tickers, 13 dates (early 4,214 / mid 4,293 / late 4,301 rows). Every covered ticker belongs to a logged multi-leg ticket (leg count 2-150); no single-leg ticket log exists, so the uncovered group cannot be treated as single-leg.

| Leg-count test | Estimate | Date 95% CI | p | BH q |
|---|---:|---|---:|---:|
| covered late-vs-early gap > 0 | -0.0178 | [-0.0317, -0.0034] | 0.018 | 0.072 |
| covered minus uncovered gap > 0 | -0.0080 | [-0.0266, +0.0092] | 0.452 | 0.602 |
| high minus low leg-count gap > 0 | -0.0017 | [-0.0332, +0.0351] | 0.863 | 0.863 |
| continuous late-gap x log(leg count) > 0 | -0.0119 per log unit (-0.0082 per doubling) | [-0.0428, +0.0121] | 0.302 | 0.602 |

Leg-count bins (late-vs-early gap, ask slopes):

| Ticket legs | n rows | Dates | Late gap | Date 95% CI | Early / mid / late slopes |
|---|---:|---:|---:|---|---|
| 2-19 | 490 | 7 | +0.0082 | [-0.0937, +0.0497] | 1.326 / 1.323 / 1.334 |
| 20-39 | 2,897 | 9 | -0.0242 | [-0.0539, +0.0068] | 0.943 / 0.920 / 0.919 |
| 40-69 | 7,750 | 11 | -0.0170 | [-0.0376, -0.0001] | 1.025 / 1.021 / 1.008 |
| 70+ | 1,671 | 5 | -0.0167 | [-0.0323, +0.0094] | 1.069 / 1.053 / 1.052 |

No leg-count test supports the hypothesis; all BH q >= 0.072 and the covered-subset point direction is negative. There is no evidence that multi-leg tickets have a larger positive late-bucket slope gap.

## 4. Results — multi-season real-vig consensus proxy (strict season walk-forward)

OOS pooled test seasons: 40,566 rows, 204 dates (2025-26 all sports + 2026-27 NHL); 5,035 early rows / 124 dates and 35,531 late rows / 204 dates. Over-side fair consensus probability; bucket slope interaction model; B = 1000 date-cluster bootstrap.

| Bucket | OOS rows | Dates | Mean TTE (min) | Mean p | Hit rate | Slope |
|---|---:|---:|---:|---:|---:|---:|
| early (>180m) | 5,035 | 124 | 436.1 | 0.4968 | 0.4755 | **1.0780** |
| late (<60m) | 35,531 | 204 | 10.4 | 0.4912 | 0.4729 | **1.0806** |

| Multi-season gap test | Estimate | Date 95% CI | p | BH q |
|---|---:|---|---:|---:|
| signed `b_late - b_early` | +0.0027 | [-0.2719, +0.2449] | 0.973 | 0.973 |
| abs `|b_late-1| - |b_early-1|` | +0.0027 | [-0.2719, +0.1001] | 0.703 | 0.973 |

- **No support.** The early bucket is too thin (5,035 OOS rows across 124 dates) and event/date heterogeneity makes the CI wide; point estimate is near 0.
- Per sport OOS late-vs-early gap: NBA +0.166 (CI [-0.265, +0.644], p = 0.479, n = 22,824); NFL -0.010 (CI [-0.340, +0.399], p = 0.962, n = 10,198); NHL -0.015 (CI [-0.459, +0.327], p = 0.902, n = 7,544). No sport shows a significant positive gap, and signs are inconsistent.
- OOS Brier/log-loss: bucket calibration vs raw improves Brier -0.000336 (CI [-0.000546, -0.000129], p = 0.006) and log-loss -0.000695 (CI [-0.001139, -0.000254], p = 0.006). Again, **bucket - global** is +0.000008 Brier (CI [-0.000051, +0.000062], p = 0.759) and +0.000014 log-loss (p = 0.793): the small gain is a global intercept/slope correction, not TTE bucketing.
- Train-fold slopes: fold 0 early 1.297, late 1.058; fold 1 early 1.146, late 1.062. The early slope estimate is unstable across folds, further limiting power for a late-vs-early gap.

## 5. CoS-064 / CoS-108 compliance

- Banned synthetic asks: no `translated_main_fair` rows; F3 uses real Kalshi yes/no asks, and the multi-season panel uses real-vig multi-book consensus (not synthetic fair==ask).
- ET slate-date joins: Dec-2026 `slate_date` is computed from UTC `game_start_utc` converted to `America/New_York`; no raw UTC date slicing on box-score/JSON timestamps.
- F3 coverage gate: 22 ET dates and 32,288 unique real-ask legs (181,556 selected rows; 142,656 OOS rows, 17 held-out dates), satisfying 15+ dates and 23k+ legs; not single-date `real_kalshi_combos.jsonl`.
- Maker claims: none. All ROI is taker at real ask with exact ceil fee; no maker ROI or maker adverse-selection claim is made, so the fill-conditional maker simulator is not invoked.
- Compute plane: panel preparation and all bootstrap/walk-forward work ran off-box in an Agent37 Tier 2 sandbox (4 vCPU / 8 GB, 30 s job time, about $0.0006 estimated); local work was lightweight projection/aggregation only. Raw quote DBs were never opened.
- Disk hygiene: compact selected parquet panels and Agent37 job scratch files were removed after the results JSON was saved; only scripts, compact JSONs, and this report remain.

## 6. Why it missed

- Population mismatch with the source claim: arXiv:2607.14430 studies Kalshi **moneyline** calibration near expiry (last 10 minutes); our real-ask panel is mostly sports **props/spreads/totals** (NBA/NCAAB/NHL) and our late bucket is <60 min, where the observed curvature is flat.
- The real hypothesis is about a multi-season Kalshi real-ask TTE panel; that panel does not exist. The available multi-season proxy is sportsbook consensus, and its early bucket is thin (5,035 OOS rows), which leaves wide CIs and cannot confirm a small gap. The Dec-2026 real-ask single-season panel is well-powered and finds the gap point-negative with a tight CI.
- Fee and vig structure dominate any sub-1 percent calibration deviation: all-leg fee ROI is about -4.5%, a 1c RFQ haircut takes it to about -6.3%, and no calibrated edge selection selects even one leg after fee. The small global slope improvement (slope 1.02) is too small to overcome taker fees.
- Leg-count evidence is limited: ticket leg counts exist for only 2,159 F3 tickers (13 dates) and every covered leg is multi-leg; single-leg ticket coverage is absent, so the exact multi-leg vs single-leg contrast cannot be tested directly.

## 7. Next hypothesis

Build a read-only multi-season Kalshi quote-timestamp + scheduled-tip export (join archived quote snapshots to event `start_utc` and settled legs) and re-test the **last 10 minutes** (T-15m and T-2m) with a quote-age/staleness interaction on multi-leg RFQ tickets; separately audit whether the production `parlay_calib_v1` map should be disabled for real Kalshi ask inputs, since it was worse than raw ask in this Dec-2026 window.

## 8. Artifacts

- Report: `research/freebuff_runs/disc011_tte_bucket_real_ask_calibration_multisea.md`
- Metrics JSON: `research/freebuff_runs/disc011_work/results_disc011.json`
- Coverage JSON: `research/freebuff_runs/disc011_work/coverage_disc011.json`
- Prep script: `research/freebuff_runs/disc011_work/prep_disc011_inputs.py`
- Analysis script: `research/freebuff_runs/disc011_work/disc011_analysis.py`
- Agent37 run log: `research/freebuff_runs/disc011_work/agent37_run.log`
- Source inputs (read-only): `research/model_continuous/quote_time_log/log/snap_*.parquet`, `research/forward_tracker/results.jsonl`, `research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv`, `data/parlay_calib_v1.json`, `data/real_kalshi_combos.jsonl`.
