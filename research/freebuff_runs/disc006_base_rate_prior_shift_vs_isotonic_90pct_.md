# DISC-006: Frozen base-rate prior shift vs isotonic and Platt for real-ask 90%+ leg calibration (NCAAB and NBA)

**Verdict: NO EDGE** — The frozen base-rate prior shift does not meet the pass gate. It improves Brier and ECE point estimates versus the raw ask in both sports (NBA +0.000080 Brier, +0.001594 ECE; NCAAB +0.000038 Brier, +0.003710 ECE), but every date-clustered 95% CI includes zero, BH/Holm fail, and the NBA prior shift is worse than both isotonic and Platt on Brier and ECE. NCAAB is the only sport where the prior shift beats raw, isotonic and Platt on point estimates; its Brier CI still includes zero, and for 10–40 leg products the prior shift **significantly worsens** joint Brier (Δ = −0.007204, BH q = 0.0012). No model survives taker fees or the 5% RFQ haircut, and no ROI/EDGE claim is made.

## Scope and hard rules

- Research only. No bets, no trading API, no live model/recorder/refresh loop/watchdog/port 8787/running process touched, no credential file read, no git commit/push, no queue edit.
- SQLite was opened only read-only with `file:/workspace/master-betting/data/odds_hist.db?mode=ro` for a coverage probe (`prop_lines`: 689,912 rows, 2023-09-08 → 2026-10-21, NBA/NFL/NHL, no NCAAB). All modeling panels come from existing derived parquet files, as preferred by the hard rules. No database was written, vacuumed or checkpointed.
- All new files are inside `research/freebuff_runs/`: this report, the script, and one compact JSON. No raw prediction CSV/parquet dumps were written, so no disk cleanup was needed.
- Selection: 90%+ legs with `ask >= 0.90`, one row per leg, after excluding invalid asks `>= 1.0` (NCAAB Dec panel has 916 rows at `ask == 1.0` flagged `a_ok == False` in `ncaab_legs.parquet`; these are not executable asks and are excluded).
- Guardrail 1 (no synthetic-ask ROI claims): no ROI/EDGE claim is made. NBA historical real-vig `consensus_main` has only 13 rows with `ask >= 0.90` in 2024-25/2025-26, so the primary NBA calibration fit uses `translated_main_fair` 90%+ rows as a **zero-vig market-anchored probability proxy for calibration shape only**. A separate real-vig `consensus_main` sensitivity is reported below. The Dec 1–16 test panel uses real Kalshi asks (`price_source == 'kalshi_ask'`).
- Guardrail 2 (ET slate dates / F3 coverage): test dates are ET slate dates. The Dec 1–16 real-ask panel is multi-date: NCAAB 4,753 valid 90%+ legs / 526 games / 16 dates; NBA 2,217 valid 90%+ legs / 76 games / 13 dates. Cross-checks against `ncaab_legs.parquet` (NCAAB FWD 5,752 rows / 16 dates) and `_fbq711_work/f3_panel.parquet` (Dec 1–16: NBA 2,306 rows / 11 dates; NCAAB 4,267 rows / 12 dates) are included; no single-date `real_kalshi_combos.jsonl` slice is used. `n_days >= 14`: NCAAB 16 dates passes; NBA 90%+ subset has 13 dates (15 window dates before the 90% filter), so the strict per-sport NBA 90%+ gate fails. A post-window `f3_panel` sensitivity over Dec 3–25 has 17 NBA dates and 17 NCAAB dates.
- Guardrail 3 (maker adverse selection): not triggered; no maker-priced ROI/EDGE claim is made. Fee/RFQ survival is a probability diagnostic only.
- No Nov 28–29 fitting or scoring: the Dec 1–16 window excludes 2026-11-28/29; training seasons 2024-25 and 2025-26 predate the blackout.

## 1. Coverage audit

| Panel | Rows | Games | ET dates | Date range | Mean ask | Mean hit | ask−hit |
|---|---:|---:|---:|---|---:|---:|---:|
| Train NCAAB, `book_game_contract`, ask≥0.90 (2024-25 + 2025-26) | 2,331 | 2,331 | 256 | 2024-11-04 → 2026-03-22 | 0.9525 | 0.9421 | +1.04 pp |
| Train NBA, `translated_main_fair` proxy, ask≥0.90 (2024-25 + 2025-26) | 137,000 | 874 | 323 | 2024-10-22 → 2026-04-12 | 0.9568 | 0.9429 | +1.39 pp |
| Train NBA, real-vig `consensus_main` (all rows, any ask) | 98,462 | — | 323 | 2024-10-22 → 2026-04-12 | 0.5342 | 0.5000 | +3.42 pp |
| Train NBA, real-vig `consensus_main`, ask≥0.90 | 13 | — | — | — | 0.9668 | 1.0000 | −3.32 pp |
| **Test Dec 1–16 2026 real Kalshi, NBA ask≥0.90** | **2,217** | **76** | **13** | 2026-12-01 → 2026-12-16 | 0.9325 | 0.9116 | **+2.09 pp** |
| **Test Dec 1–16 2026 real Kalshi, NCAAB ask≥0.90** | **4,753** | **526** | **16** | 2026-12-01 → 2026-12-16 | 0.9492 | 0.9377 | **+1.15 pp** |
| Reconciliation: NCAAB `ncaab_legs.parquet` FWD ask≥0.90 | 5,752 | 538 | 16 | 2026-12-01 → 2026-12-16 | 0.9577 | 0.9445 | +1.31 pp |
| Reconciliation: `f3_panel` Dec 1–16 NBA ask≥0.90 | 2,306 | 61 | 11 | 2026-12-03 → 2026-12-16 | 0.9335 | 0.9219 | +1.15 pp |
| Reconciliation: `f3_panel` Dec 1–16 NCAAB ask≥0.90 | 4,267 | 468 | 12 | 2026-12-03 → 2026-12-16 | 0.9490 | 0.9395 | +0.94 pp |
| Excluded invalid ask=1.0 rows, Dec 1–16 | NCAAB 916; NBA 0; NHL 0 | — | — | — | — | — | — |

The `ncaab_legs` FWD count is larger because it includes 944 invalid `a_ok == False` rows with `a == 1.0`; after excluding those it has 4,808 valid rows versus 4,753 in `fs_parlay_forward_legs.parquet`.

## 2. Method

- **Prior shift (Zajac and Dyrek, arXiv 2611.26716):** move the forecast logit to the historical base-rate logit using a frozen, test-outcome-free rule:
  `p_shift = clip(sigmoid(logit(ask) + w · δ))`, where `δ = logit(base_rate) − mean_train_logit(ask)`.
  `base_rate` and `mean_train_logit` come only from 2024-25 + 2025-26. A stat-level δ is used when that stat has ≥100 training 90%+ rows; otherwise the sport-level δ is used. `w` is fitted per sport on the training 90%+ panel by log-loss and frozen. `w = 0` is the raw ask; `w = 1` is the paper's pure mean-logit shift. (A Brier-fitted `w` is reported as sensitivity.)
- **Platt:** `logit(p) = a + b · logit(ask)`, fitted by log-loss on the training 90%+ panel.
- **Isotonic:** `IsotonicRegression(y ~ ask, out_of_bounds='clip')`, fitted on the 1-cent ask grid (matching Kalshi's cent grid) on the training 90%+ panel; avoids tiny-continuous-ask boundary artifacts at exact test asks such as 0.90.
- **Evaluation:** Dec 1–16 2026 real Kalshi asks with `ask >= 0.90`. Metrics: Brier, log-loss, ECE with fixed bins (`<0.50`, `0.50–0.80`, `0.80–0.85`, `0.85–0.90`, `0.90–0.92`, `0.92–0.94`, `0.94–0.96`, `0.96–0.98`, `0.98–1.0`), and mean predicted probability vs realized hit rate.
- **Uncertainty:** date-clustered bootstrap, B = 5,000, seed 2026-12-26. Improvement = raw loss − candidate loss (positive = candidate better); two-sided p. ECE differences are bootstrapped by date using fixed bins.
- **Multiplicity:** BH q and Holm p over the 6-test family (3 calibrators × 2 sports) per metric; pooled family of 3 calibrators per metric is also reported.
- **Joint products:** deterministic non-overlapping bundles of k = 10, 20, 30, 40 legs within each sport-date, ordered by leg key; predicted joint probability = product of leg probabilities (independence approximation); realized joint outcome = product of leg hits. Reported as joint Brier and joint MAE.
- **Production baseline:** `cap94 = min(ask, 0.94)` and `cap95 = min(ask, 0.95)` (the current NCAAB ask-cap baseline family from DISC-004/005), compared against raw ask.
- **Fee / RFQ diagnostic:** exact Kalshi taker fee `ceil(0.07 · p · (1 − p) · 100)/100`; RFQ sensitivity applies a 5% payout haircut (`H = 0.95`). Probability diagnostic only; no ROI claim.

## 3. Frozen fit parameters (2024-25 + 2025-26 only)

| Sport | Train rows | Train dates | Mean ask | Mean hit | Base rate | Mean train logit | Sport δ | Fitted prior-shift w (log-loss) | Brier-fit w sensitivity | Platt a | Platt b |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 137,000 | 323 | 0.9565 | 0.9429 | 0.9429 | 3.3500 | −0.5456 | 0.5798 | 0.4322 | 0.5666 | 0.7075 |
| NCAAB | 2,331 | 256 | 0.9525 | 0.9421 | 0.9421 | 3.2522 | −0.4631 | 0.4616 | 0.4705 | −0.3846 | 1.0613 |

NBA stat-level δ: assists −0.6012 (b=0.9453), points −0.5971 (b=0.8992), rebounds −0.4359 (b=0.9495), threes −0.4913 (b=0.9542). NCAAB training 90%+ rows are moneyline only, so NCAAB test spread/total legs use the sport-level δ (−0.4631, b=0.9421); 4,534 of 4,753 NCAAB test legs use sport-level and 219 use moneyline stat-level. NBA: 2,166 test legs use stat-level and 51 use sport-level fallback.

## 4. Dec 1–16 2026 real-ask results (ask≥0.90)

### NBA (n = 2,217, 76 games, 13 dates; mean ask 0.9325, hit 0.9116)

| Model | Brier | Log-loss | ECE | Mean p | ΔBrier vs raw [95% CI] | p2 | ΔECE vs raw [95% CI] | p2 |
|---|---:|---:|---:|---:|---|---:|---|---:|
| raw ask | 0.081342 | 0.309877 | 0.021218 | 0.9325 | — | — | — | — |
| prior shift | 0.081262 | 0.306860 | 0.019624 | 0.9111 | +0.000080 [−0.000531, +0.000512] | 0.768 | +0.001594 [−0.015935, +0.016570] | 0.850 |
| isotonic | 0.080921 | 0.303102 | 0.014692 | 0.9205 | +0.000421 [−0.000052, +0.000856] | 0.077 | +0.006526 [−0.005364, +0.013669] | 0.250 |
| Platt | 0.080927 | 0.303275 | 0.015590 | 0.9200 | +0.000415 [−0.000073, +0.000886] | 0.099 | +0.005628 [−0.006650, +0.010698] | 0.331 |

- NBA prior shift improves Brier and ECE vs raw only in point estimate; its CI includes zero. Isotonic and Platt have lower Brier and lower ECE than the prior shift.
- Isotonic and Platt reduce log-loss significantly vs raw (isotonic Δ +0.006775 [+0.000570, +0.013776], p2 = 0.029; Platt Δ +0.006602 [−0.000051, +0.013192], p2 = 0.053), but not Brier/ECE at 0.05.

### NCAAB (n = 4,753, 526 games, 16 dates; mean ask 0.9492, hit 0.9377)

| Model | Brier | Log-loss | ECE | Mean p | ΔBrier vs raw [95% CI] | p2 | ΔECE vs raw [95% CI] | p2 |
|---|---:|---:|---:|---:|---|---:|---|---:|
| raw ask | 0.057955 | 0.231860 | 0.011833 | 0.9492 | — | — | — | — |
| prior shift | 0.057917 | 0.230554 | 0.008123 | 0.9381 | +0.000038 [−0.000166, +0.000196] | 0.718 | +0.003710 [−0.005720, +0.008278] | 0.581 |
| isotonic | 0.058091 | 0.232198 | 0.008638 | 0.9380 | −0.000135 [−0.000394, +0.000102] | 0.272 | +0.003195 [−0.004798, +0.007101] | 0.626 |
| Platt | 0.057952 | 0.231144 | 0.009451 | 0.9379 | +0.000003 [−0.000229, +0.000187] | 0.995 | +0.002382 [−0.006757, +0.007750] | 0.756 |

- NCAAB prior shift is the best of the four on Brier and ECE point estimates, but the Brier improvement is tiny (+0.000038, CI includes 0), the ECE CI includes 0, and BH/Holm fail. Only the log-loss improvement vs raw is nominally significant (Δ +0.001306 [+0.000144, +0.002465], p2 = 0.026; BH q = 0.0876, Holm p = 0.154 after the 6-test family).

### Pooled across sports (n = 6,970, 602 games, 16 dates)

| Model | Brier | Log-loss | ECE |
|---|---:|---:|---:|
| raw ask | 0.065394 | 0.256676 | 0.014818 |
| prior shift | 0.065343 | 0.254825 | 0.011356 |
| isotonic | 0.065352 | 0.254751 | 0.009710 |
| Platt | 0.065260 | 0.254087 | 0.009318 |

Pooled, Platt has the lowest Brier and lowest ECE; isotonic is second on ECE; prior shift is third on Brier and ECE.

### Multiplicity (BH q / Holm p, per metric family of 3 calibrators × 2 sports)

| Sport | Calibrator | Metric | Δ vs raw | 95% CI | p2 | BH q | Holm p |
|---|---|---|---:|---|---:|---:|---:|
| NBA | prior_shift | Brier | +0.000080 | [−0.000531, +0.000512] | 0.768 | 0.921 | 1.000 |
| NBA | prior_shift | ECE | +0.001594 | [−0.015935, +0.016570] | 0.850 | 0.850 | 1.000 |
| NBA | prior_shift | joint Brier | +0.002822 | [−0.012003, +0.016358] | 0.693 | 0.693 | 0.902 |
| NCAAB | prior_shift | Brier | +0.000038 | [−0.000166, +0.000196] | 0.718 | 0.921 | 1.000 |
| NCAAB | prior_shift | ECE | +0.003710 | [−0.005720, +0.008278] | 0.581 | 0.850 | 1.000 |
| NCAAB | prior_shift | joint Brier | **−0.007204** | **[−0.011322, −0.003393]** | **0.0004** | **0.0012** | **0.0024** |
| NCAAB | isotonic | joint Brier | −0.008089 | [−0.012657, −0.003568] | 0.0004 | 0.0012 | 0.0024 |
| NCAAB | platt | joint Brier | −0.007503 | [−0.011547, −0.003681] | 0.0008 | 0.0016 | 0.0032 |

No non-joint primary test for any calibrator survives BH/Holm. The only multiplicity survivors are negative joint-Brier results for NCAAB, where all three calibrators are worse than the raw ask for 10–40 leg products.

### Reliability by ask bin (mean ask → mean hit; calibrated mean p)

- NBA: `[0.90,0.94)` ask 0.9244 hit 0.9097 (prior 0.9005, iso 0.9116, Platt 0.9122); `[0.94,0.96)` 0.9552/0.9398; `[0.96,0.98)` 0.9700/0.9148; `[0.98,0.99)` 0.9800/0.8947; `[0.99,1.0]` 0.9900/0.8333. The top NBA bins are badly overconfident (small n: 176 / 95 / 36 legs).
- NCAAB: `[0.90,0.94)` 0.9261/0.9161; `[0.94,0.96)` 0.9546/0.9416; `[0.96,0.98)` 0.9700/0.9662; `[0.98,0.99)` 0.9800/0.9730; `[0.99,1.0]` 0.9900/0.9615. Overconfidence is concentrated at the very top 0.99 bin.

## 5. Joint-probability error for 10–40 leg products

Independence-product bundles formed within each sport-date.

| Sport | k | Bundles | Empirical all-hit | Raw pred / Brier | Prior-shift pred / Brier | Isotonic pred / Brier | Platt pred / Brier |
|---|---:|---:|---:|---|---|---|---|
| NBA | 10 | 214 | 0.4299 | 0.4985 / 0.25188 | 0.3955 / 0.24871 | 0.4375 / 0.24648 | 0.4354 / 0.24651 |
| NBA | 20 | 103 | 0.1748 | 0.2493 / 0.15474 | 0.1571 / 0.14852 | 0.1920 / 0.14779 | 0.1902 / 0.14768 |
| NBA | 30 | 69 | 0.0870 | 0.1249 / 0.08276 | 0.0627 / 0.08116 | 0.0843 / 0.08042 | 0.0831 / 0.08034 |
| NBA | 40 | 48 | 0.1042 | 0.0628 / 0.09556 | 0.0251 / 0.09983 | 0.0372 / 0.09803 | 0.0365 / 0.09809 |
| NCAAB | 10 | 470 | 0.6213 | 0.5932 / 0.23783 | 0.5272 / 0.24652 | 0.5265 / 0.24750 | 0.5263 / 0.24696 |
| NCAAB | 20 | 231 | 0.3636 | 0.3509 / 0.23044 | 0.2771 / 0.23793 | 0.2763 / 0.23931 | 0.2761 / 0.23813 |
| NCAAB | 30 | 152 | 0.2237 | 0.2070 / 0.17459 | 0.1452 / 0.18020 | 0.1447 / 0.18038 | 0.1444 / 0.18040 |
| NCAAB | 40 | 111 | 0.1261 | 0.1232 / 0.10939 | 0.0770 / 0.11190 | 0.0766 / 0.11231 | 0.0765 / 0.11195 |

Pooled joint: raw Brier 0.20303 (pred 0.3927 vs hit 0.3898), prior shift 0.20712 (pred 0.3210), isotonic 0.20723 (pred 0.3310), Platt 0.20683 (pred 0.3304). For NCAAB, the calibrators under-predict long products and are significantly worse than raw (joint-Brier CIs exclude zero, BH q ≤ 0.0016). For NBA, the prior shift helps joint Brier in point estimate at k = 10/20/30 (+0.002822 pooled, CI includes zero) but is worse at k = 40 and worse than isotonic/Platt pooled.

## 6. Production baseline comparison (cap94 / cap95)

| Sport | Baseline | Brier | ECE | ΔBrier vs raw [95% CI] | p2 | ΔECE vs raw [95% CI] | p2 |
|---|---|---:|---:|---|---:|---|---:|
| NBA | cap94 | 0.080680 | 0.013924 | +0.000663 [−0.000032, +0.001500] | 0.065 | +0.007294 [−0.000474, +0.008850] | 0.066 |
| NBA | cap95 | 0.080823 | 0.016883 | +0.000519 [+0.000044, +0.001076] | **0.017** | +0.004335 [+0.001925, +0.006516] | **0.012** |
| NCAAB | cap94 | 0.058065 | 0.013844 | −0.000109 [−0.000537, +0.000435] | 0.657 | −0.002011 [−0.010379, +0.010913] | 0.794 |
| NCAAB | cap95 | 0.057922 | 0.008458 | +0.000033 [−0.000284, +0.000461] | 0.851 | +0.003375 [−0.004806, +0.012887] | 0.420 |

Current production baseline behavior is sport-specific: cap95 significantly improves NBA Brier and ECE over raw ask, while on NCAAB cap95 is statistically tied with raw ask and prior shift (point Brier prior shift 0.057917 vs cap95 0.057922; ECE prior shift 0.008123 vs cap95 0.008458).

## 7. Sensitivity checks

- **Brier-fitted prior-shift weight:** NBA w = 0.4322 → Brier 0.081180 (Δ +0.000163 vs raw, CI [−0.000274, +0.000470]); NCAAB w = 0.4705 → Brier 0.057920 (Δ +0.000036, CI [−0.000169, +0.000195]). Same conclusion: small point gains, CIs include zero.
- **Real-vig NBA `consensus_main` sensitivity:** fitted on all 98,462 real-vig NBA rows (mean ask 0.534, hit 0.500; only 13 rows ≥0.90) and applied frozen to the Dec 2026 90%+ real-Kalshi panel: prior shift w = 0.9975, mean p 0.9233, Brier 0.081173 (Δ +0.000169 vs raw, CI [−0.000082, +0.000357], p2 = 0.169), ECE 0.016196 (best of the four); Platt Brier 0.081283, ECE 0.019782; isotonic overfits the tiny high-ask real-vig tail and degenerates (mean p 0.99, Brier 0.086740). Real-vig sensitivity agrees that the prior shift may slightly reduce NBA overconfidence, but the improvement is not significant.
- **Extended post-window `f3_panel` (Dec 3–25, ≥14 dates per sport):** NBA n = 4,132 / 17 dates: prior shift Brier 0.067939 vs raw 0.067745 (Δ −0.000195, CI [−0.000542, +0.000122]); isotonic 0.067717; Platt 0.067712. NCAAB n = 5,932 / 17 dates: prior shift 0.058133 vs raw 0.058296 (Δ +0.000163, CI [−0.000049, +0.000375]); Platt 0.058141; isotonic 0.058326. The NBA reversal in the larger Dec 3–25 panel further weakens the prior-shift case; NCAAB point improvement remains small with CI including zero.
- **n_days:** Dec 1–16 window: NCAAB 16 dates (passes ≥14), NBA 15 window dates but only 13 dates in the 90%+ subset (fails strict ≥14 for the scored subset). The extended Dec 3–25 sensitivity has 17 dates for both sports.

## 8. Fee / RFQ-haircut survival (diagnostic only; no ROI/EDGE claim)

Mean model-implied edge per $1-payout contract (pp):

| Sample | Model | Gross edge | After taker fee | After fee + 5% RFQ haircut |
|---|---|---:|---:|---:|
| NBA | raw ask | 0.00 | −1.00 | −5.96 |
| NBA | prior shift | −2.14 | −3.14 | −8.10 |
| NBA | isotonic | −1.21 | −2.21 | −7.17 |
| NBA | Platt | −1.25 | −2.25 | −7.21 |
| NCAAB | raw ask | 0.00 | −1.00 | −6.05 |
| NCAAB | prior shift | −1.11 | −2.11 | −7.16 |
| NCAAB | isotonic | −1.13 | −2.13 | −7.18 |
| NCAAB | Platt | −1.13 | −2.13 | −7.18 |
| Pooled | raw ask | 0.00 | −1.00 | −6.02 |
| Pooled | prior shift | −1.44 | −2.44 | −7.46 |
| Pooled | isotonic | −1.15 | −2.15 | −7.17 |
| Pooled | Platt | −1.17 | −2.17 | −7.19 |

Realized hit − ask is −2.09 pp (NBA) and −1.15 pp (NCAAB); after taker fee it is −3.10 pp and −2.15 pp. No model has positive gross edge, and none survives the taker fee or the RFQ haircut. This is a probability-calibration study, not a bet edge.

## 9. Pass gate and why NO EDGE

| Gate item | NBA | NCAAB |
|---|---|---|
| Prior shift Brier < raw ask | Yes (+0.000080) | Yes (+0.000038) |
| Prior shift ECE < raw ask | Yes (+0.001594) | Yes (+0.003710) |
| Prior shift Brier < isotonic | **No** (0.081262 > 0.080921) | Yes |
| Prior shift Brier < Platt | **No** (0.081262 > 0.080927) | Yes |
| Prior shift ECE < isotonic | **No** (0.019624 > 0.014692) | Yes |
| Prior shift ECE < Platt | **No** (0.019624 > 0.015590) | Yes |
| Date-clustered 95% CI excludes zero vs raw (Brier) | **No** [−0.000531, +0.000512] | **No** [−0.000166, +0.000196] |
| Date-clustered 95% CI excludes zero vs raw (ECE) | **No** [−0.015935, +0.016570] | **No** [−0.005720, +0.008278] |
| BH/Holm q ≤ 0.05 (Brier, ECE) | **No** | **No** |
| n_days ≥ 14 (scored 90%+ subset) | **No** (13) | Yes (16) |
| Fee / RFQ survival | No | No |

Why NO EDGE rather than DEPLOYABLE FIX:

- The pass rule requires the prior shift to have lower Brier **and** ECE than raw, isotonic and Platt in both sports, with a CI excluding zero against raw. NBA fails against both isotonic and Platt, and both CI gates fail in both sports.
- NCAAB is the one favorable case, but its Brier gain is 0.000038 and its ECE gain 0.00371 with date-clustered CIs spanning zero; BH/Holm fail for both. For 10–40 leg products the prior shift is significantly worse than raw ask on NCAAB joint Brier (Δ −0.007204, BH q = 0.0012).
- The paper's mechanism is visible: on training data the 90%+ ask is ~1.0–1.4 pp above the realized base rate, so shifting logits toward the base rate lowers the NBA Dec mean p from 0.9325 to 0.9111 (near the realized 0.9116) and the NCAAB mean p from 0.9492 to 0.9381 (near 0.9377). But Platt and isotonic capture the same level correction with better Brier/ECE on NBA, and the frozen prior shift does not beat them; on long bundles the shift under-predicts joint hit rates.
- No model survives fees or the RFQ haircut, so there is no EDGE and no ROI claim. Keep the current production rule (ask or the 0.94–0.95 cap); do not replace it with the frozen prior shift.

## 10. Next hypothesis

Test the level-correction idea with a per-sport, per-stat isotonic/Platt calibrator fit on a full real-vig historical NBA ask panel (not the zero-vig translated proxy), and pre-register a longer Dec 2026–Jan 2027 real-Kalshi window with ≥14 scored 90%+ dates for NBA. Also test whether a fixed 0.94–0.95 cap is simpler and as good as fitted Platt/isotonic on real Kalshi 90%+ legs, especially for 10–40 leg products where all per-leg calibrators under-predicted NCAAB joint hits.

## Artifacts

- Script: `research/freebuff_runs/disc006_base_rate_prior_shift_vs_isotonic_90pct_.py`
- Compact JSON: `research/freebuff_runs/disc006_base_rate_prior_shift_vs_isotonic_90pct_.json`
- This report: `research/freebuff_runs/disc006_base_rate_prior_shift_vs_isotonic_90pct_.md`
- No raw prediction CSV/parquet dumps were created or retained. No shared input parquet was modified or deleted.
