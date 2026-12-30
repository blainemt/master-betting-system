# FBQ-931: fee-adjusted EV of DISC-012 NCAAB prior shift on NO side at 3-15c asks

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: high: the frozen prior shift can add at most +0.545pp to fair NO, below the always-$0.01 taker fee (100bp) at every 3-15c ask; realized low-ask NO hit rate (8.17%) is below the mean real ask (9.60%) before any fee, and every fee-adjusted ROI cell has a clustered 95% CI lower bound <= 0 (all but tiny non-significant positive points with CI spanning zero).

**Strongest counterargument first:** At 3-15c NO asks the exact taker fee is always 1 cent (6.7-33% of stake), and the frozen DISC-012 shift is only -0.545pp on every leg: even the most favorable YES-overpricing complement gives fair NO = no_bid + 0.545pp, which is below the NO ask whenever the spread exceeds 0.545pp (real 1-5c spreads), so p_shift - ask <= +0.045pp < 1.00pp fee. The realized low-ask NO hit rate is also below ask (overpriced, not underpriced).

## Scope, data, and guardrails

- Research only; no bets, no trading API, no RFQs, no live model/recorder/watchdog/port 8787/forever2.sh touched, no credentials read, no SQLite database opened, no git commit/push.
- Primary real-ask panel: NCAAB NO-side legs from `research/model_continuous/quote_time_log/log/snap_*.parquet` at fixed **T-60 minutes_to_tip** (last pregame snapshot with `minutes_to_tip >= 60`, earliest fallback), real Kalshi NO ask in `[0.03, 0.15]`, NO spread `ask - bid <= 0.05`, joined to `research/forward_tracker/results.jsonl` (`result in yes/no`); ET `slate_date` converted from `game_start_utc` to `America/New_York` (no UTC string slicing).
- Frozen DISC-012 NCAAB_2026-27 prior shift (same as parent FBQ-914): `p_shift = clip(ask + lambda * delta_side, 0.01, 0.99)`, `lambda = 0.523213`, `delta_yes = -0.010441`, `delta_no = -0.010415`; own-side `p_shift - ask = -0.545pp` on every leg.
- Hypothesis-consistent NO-side variants: `p_comp_ask = 1 - clip(yes_ask + lambda*delta_yes)` (YES ask overpriced -> fair NO = no_bid + 0.545pp; edge vs NO ask = 0.545pp - spread), and `p_comp_mid = 1 - clip(yes_mid + lambda*delta_yes)` (edge = 0.545pp - spread/2). `p_direct = clip(ask_no + lambda*delta_no)`. Exact taker fee `ceil(0.07*ask*(1-ask)*100)/100` dollars per contract; fee is $0.01 on every 3-15c row.
- Fixed split: Dec-2026 Kalshi train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date (2026-12-23); zero game overlap; no Nov 28-29 fitting or scoring. Canonical FBQ-911 **Design B** rolling-origin 3-fold expanding OOS also evaluated (each ET date OOS once, 15 NCAAB test dates).
- Guardrail 1: `translated_main_fair` rows used = 0. Guardrail 2: ET slate dates used; full F3 coverage audit = **33736 joined tickers / 22 ET dates** (2026-12-03 -> 2026-12-27), full F3 gate = **True**. Guardrail 3: no maker-priced ROI/EDGE claim and no maker simulation run.
- Historical NCAAB low-ask NO walk-forward uses `fs_parlay_legs.parquet` `book_game_contract` (real-vig book proxy; not a Kalshi ask, no real-ask ROI claim); parent forward replication uses `fs_parlay_forward_legs.parquet` `kalshi_ask` (28 rows, 14 dates).

## 1. Coverage audit

| Panel | Rows | Games | ET dates | Date range | Mean ask | Mean hit | Mean spread |
|---|---:|---:|---:|---|---:|---:|---:|
| Fixed-T60 real Kalshi NCAAB NO 3-15c legs (settled join) | 2,484 | 675 | 19 | 2026-12-03 -> 2026-12-23 | 0.0960 | 0.0817 | 0.0281 |
| Fixed train 2026-12-03..2026-12-10 | 1,034 | 295 | 8 | 2026-12-03 -> 2026-12-10 | 0.1000 | 0.0957 | n/a |
| Fixed test 2026-12-11..2026-12-23 | 1,450 | 380 | 11 | 2026-12-11 -> 2026-12-23 | 0.0932 | 0.0717 | n/a |
| FBQ-911 Design B OOS pooled | 1,884 | 490 | 15 | 2026-12-07 -> 2026-12-23 | 0.0941 | 0.0748 | n/a |

- Fixed-T60 target reached: 0.9231; mean spread: 0.0281; exact taker fee values: [0.01].
- Complement audit: max |no_ask - (1 - yes_bid)| = 5.55e-17; max |yes_ask - (1 - no_bid)| = 1.11e-16.
- Fixed split train/test game overlap = 0; bad Nov 28-29 dates present = []. Fixed test window has **11 ET dates (<15)**; Design B OOS has **15 ET dates (>=15)**.
- Design B OOS dates (15): 2026-12-07, 2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-14, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-19, 2026-12-21, 2026-12-22, 2026-12-23.
- Model_p coverage = 0.7524; team_rest_days coverage = 0.7742; line_vs_mode_dist coverage = 0.9344; B1 coverage = 65 rows.

## 2. Main results — frozen p_shift fee-adjusted EV on low-ask NO

### 2a. FBQ-911 Design B OOS (primary; 15 ET dates)

| Metric | Value |
|---|---:|
| OOS legs / games / ET dates | 1,884 / 490 / 15 |
| Mean ask / mean hit | 0.0941 / 0.0748 |
| Gross edge (hit - ask) | -1.929 pp |
| Exact taker fee (mean) | $0.0100 |
| All-row post-fee edge / ROI (buy all NO 3-15c) | -2.929 pp / -0.2813 |
| All-row post-fee ROI 95% CI (ET-date cluster) | [-0.4836, -0.0966] |
| All-row post-fee ROI 95% CI (game cluster) | [-0.4504, -0.1028] |
| **Selected bets for primary p_comp_ask (edge > fee)** | **0** |

| Predictor | n | mean p | mean hit | cal gap (pp) | Brier | log-loss | mean model edge (pp) | max edge (pp) | n_take (edge>fee) | take ROI (CI date) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| p_raw | 1,884 | 0.0941 | 0.0748 | +1.929 | 0.06815 | 0.25686 | +0.000 | +0.000 | 0 | n/a (n_take=0) |
| p_mid | 1,884 | 0.0808 | 0.0748 | +0.594 | 0.06775 | 0.25334 | -1.334 | -0.500 | 0 | n/a (n_take=0) |
| p_direct | 1,884 | 0.0887 | 0.0748 | +1.384 | 0.06797 | 0.25536 | -0.545 | -0.545 | 0 | n/a (n_take=0) |
| p_comp_ask | 1,884 | 0.0730 | 0.0748 | -0.182 | 0.06774 | 0.25266 | -2.111 | -0.454 | 0 | n/a (n_take=0) |
| p_comp_mid | 1,884 | 0.0862 | 0.0748 | +1.141 | 0.06785 | 0.25444 | -0.788 | +0.046 | 0 | n/a (n_take=0) |
| p_shadow | 1,345 | 0.0824 | 0.0736 | +0.882 | 0.06957 | 0.26498 | -1.289 | +78.746 | 310 | -0.2612 [-0.4936, +0.0096] |
| p_retrained (fold-fit) | 1,884 | 0.0836 | 0.0748 | +0.877 | 0.06815 | 0.25640 | -1.052 | +0.000 | 0 | n/a (n_take=0) |

**Shadow model take cell:** n_take=310 over 15 dates; take ROI -0.2612 [-0.4936, +0.0096]; price-matched placebo comparison in Section 3.

### 2b. Parent fixed split test (2026-12-11..2026-12-23; 11 ET dates)

- Test legs 1,450, games 380, ET dates 11; mean ask 0.0932, mean hit 0.0717, gross edge -2.152 pp, mean fee $0.0100.
- All-row post-fee edge / ROI: -3.152 pp / -0.3053; 95% CI date [-0.5390, -0.0755], game [-0.4934, -0.0920].

| Predictor | n | mean p | mean hit | Brier | log-loss | mean model edge (pp) | n_take (edge>fee) | take ROI (CI date) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| p_raw | 1,450 | 0.0932 | 0.0717 | 0.06569 | 0.25036 | +0.000 | 0 | n/a (n_take=0) |
| p_mid | 1,450 | 0.0804 | 0.0717 | 0.06519 | 0.24619 | -1.288 | 0 | n/a (n_take=0) |
| p_direct | 1,450 | 0.0878 | 0.0717 | 0.06549 | 0.24876 | -0.545 | 0 | n/a (n_take=0) |
| p_comp_ask | 1,450 | 0.0730 | 0.0717 | 0.06507 | 0.24474 | -2.019 | 0 | n/a (n_take=0) |
| p_comp_mid | 1,450 | 0.0858 | 0.0717 | 0.06531 | 0.24745 | -0.741 | 0 | n/a (n_take=0) |
| p_shadow | 965 | 0.0824 | 0.0725 | 0.06921 | 0.26600 | -1.234 | 223 | -0.2901 [-0.5590, +0.0676] |

- Fixed-split retrained shift: delta_hat=-0.004207, lambda=2.6786; n_take=0.

### 2c. B1_market_close subset and Kalshi mid comparison

- B1 coverage in Design B OOS: 65 / 1884 rows (partial; cannot certify the EDGE gate). B1 and candidate metrics on the same subset:

| Predictor | n | mean p | mean hit | Brier | log-loss |
|---|---:|---:|---:|---:|---:|
| b1_close | 65 | 0.1027 | 0.0615 | 0.06516 | 0.24677 |
| p_comp_ask | 65 | 0.0678 | 0.0615 | 0.05805 | 0.22430 |
| p_comp_mid | 65 | 0.0734 | 0.0615 | 0.05821 | 0.22604 |
| p_direct | 65 | 0.0681 | 0.0615 | 0.05819 | 0.22545 |
| p_mid | 65 | 0.0679 | 0.0615 | 0.05811 | 0.22487 |
| p_raw | 65 | 0.0735 | 0.0615 | 0.05829 | 0.22660 |
| p_shadow | 55 | 0.0906 | 0.0545 | 0.05710 | 0.23373 |

### 2d. Clustered bootstrap model comparisons (Design B OOS; positive Δ = candidate better)

| Candidate vs baseline | Metric | n | Δ (positive = candidate better) | 95% CI (date) | p_two (date) | Better? |
|---|---|---:|---:|---|---:|---|
| p_direct vs p_raw | brier | 1884 | +0.000181 | [-0.0000, +0.0004] | 0.1016 | False |
| p_direct vs p_raw | logloss | 1884 | +0.001498 | [+0.0002, +0.0028] | 0.0216 | True |
| p_direct vs p_mid | brier | 1884 | -0.000214 | [-0.0005, +0.0000] | 0.0876 | False |
| p_direct vs p_mid | logloss | 1884 | -0.002025 | [-0.0041, -0.0004] | 0.0124 | False |
| p_comp_ask vs p_raw | brier | 1884 | +0.000408 | [-0.0003, +0.0013] | 0.2476 | False |
| p_comp_ask vs p_raw | logloss | 1884 | +0.004203 | [-0.0002, +0.0096] | 0.0592 | False |
| p_comp_ask vs p_mid | brier | 1884 | +0.000013 | [-0.0002, +0.0003] | 0.9094 | False |
| p_comp_ask vs p_mid | logloss | 1884 | +0.000680 | [-0.0010, +0.0028] | 0.4555 | False |
| p_comp_mid vs p_raw | brier | 1884 | +0.000300 | [+0.0000, +0.0006] | 0.0168 | True |
| p_comp_mid vs p_raw | logloss | 1884 | +0.002420 | [+0.0009, +0.0044] | 0.0012 | True |
| p_comp_mid vs p_mid | brier | 1884 | -0.000095 | [-0.0003, +0.0001] | 0.3603 | False |
| p_comp_mid vs p_mid | logloss | 1884 | -0.001103 | [-0.0025, +0.0002] | 0.1044 | False |
| p_shadow vs p_raw | brier | 1345 | -0.002781 | [-0.0048, +0.0002] | 0.0720 | False |
| p_shadow vs p_raw | logloss | 1345 | -0.012998 | [-0.0252, +0.0053] | 0.1640 | False |
| p_shadow vs p_mid | brier | 1345 | -0.003151 | [-0.0050, -0.0004] | 0.0300 | False |
| p_shadow vs p_mid | logloss | 1345 | -0.016611 | [-0.0278, +0.0005] | 0.0604 | False |
| p_retrained vs p_raw | brier | 1884 | +0.000001 | [-0.0006, +0.0007] | 0.9082 | False |
| p_retrained vs p_raw | logloss | 1884 | +0.000464 | [-0.0036, +0.0052] | 0.7698 | False |
| p_retrained vs p_mid | brier | 1884 | -0.000394 | [-0.0008, +0.0001] | 0.1356 | False |
| p_retrained vs p_mid | logloss | 1884 | -0.003059 | [-0.0060, +0.0005] | 0.0948 | False |
| p_mid vs p_raw | brier | 1884 | +0.000395 | [-0.0000, +0.0009] | 0.0812 | False |
| p_mid vs p_raw | logloss | 1884 | +0.003523 | [+0.0007, +0.0068] | 0.0092 | True |

B1 subset comparisons:

| Candidate vs baseline | Metric | n | Δ (positive = candidate better) | 95% CI (date) | p_two (date) | Better? |
|---|---|---:|---:|---|---:|---|
| p_direct vs b1_close | brier | 65 | +0.006965 | [-0.0010, +0.0196] | 0.1204 | False |
| p_direct vs b1_close | logloss | 65 | +0.021325 | [-0.0015, +0.0452] | 0.0604 | False |
| p_comp_ask vs b1_close | brier | 65 | +0.007111 | [-0.0009, +0.0201] | 0.1176 | False |
| p_comp_ask vs b1_close | logloss | 65 | +0.022475 | [-0.0010, +0.0487] | 0.0560 | False |
| p_comp_mid vs b1_close | brier | 65 | +0.006946 | [-0.0006, +0.0198] | 0.1072 | False |
| p_comp_mid vs b1_close | logloss | 65 | +0.020729 | [-0.0004, +0.0462] | 0.0544 | False |
| p_shadow vs b1_close | brier | 55 | -0.000527 | [-0.0071, +0.0070] | 0.9274 | False |
| p_shadow vs b1_close | logloss | 55 | -0.009049 | [-0.0435, +0.0288] | 0.7447 | False |
| p_mid vs b1_close | brier | 65 | +0.007045 | [-0.0010, +0.0199] | 0.1184 | False |
| p_mid vs b1_close | logloss | 65 | +0.021907 | [-0.0013, +0.0469] | 0.0592 | False |
| p_comp_ask vs p_mid | brier | 65 | +0.000065 | [-0.0000, +0.0002] | 0.4311 | False |
| p_comp_ask vs p_mid | logloss | 65 | +0.000568 | [-0.0002, +0.0019] | 0.4259 | False |

## 3. Price-matched placebo and price-band cells

| Scope | Predictor | n_take | take dates | take ROI (CI date) | placebo mean ROI | placebo p |
|---|---|---:|---:|---|---:|---:|
| designB_oos | p_shadow | 310 | 15 | -0.2612 [-0.4936, +0.0096] | -0.3421 | 0.2715 |
| fixed_test | p_shadow | 223 | 11 | -0.2901 [-0.5590, +0.0676] | -0.2965 | 0.4503 |

Price-band cells, Design B OOS (all rows, buy NO; descriptive context):

| Market x ask band | n | dates | mean ask | mean hit | gross edge (pp) | post-fee ROI | 95% CI (date) | 95% CI (game) |
|---|---:|---:|---:|---:|---:|---:|---|---|
| moneyline x 0.03-0.05 | 60 | 15 | 0.0358 | 0.0000 | -3.583 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| moneyline x 0.06-0.08 | 22 | 9 | 0.0718 | 0.1364 | +6.455 | +0.6667 | [-0.6139, +2.7383] | [-1.0000, +2.3898] |
| moneyline x 0.09-0.11 | 23 | 11 | 0.1009 | 0.0870 | -1.391 | -0.2157 | [-1.0000, +0.8658] | [-1.0000, +0.9380] |
| moneyline x 0.12-0.15 | 31 | 12 | 0.1377 | 0.0323 | -10.548 | -0.7817 | [-1.0000, -0.0936] | [-1.0000, -0.3348] |
| spread x 0.03-0.05 | 186 | 14 | 0.0399 | 0.0108 | -2.919 | -0.7847 | [-1.0000, -0.5004] | [-1.0000, -0.4451] |
| spread x 0.06-0.08 | 97 | 15 | 0.0699 | 0.0412 | -2.866 | -0.4839 | [-0.8617, -0.0415] | [-0.8771, +0.0767] |
| spread x 0.09-0.11 | 68 | 15 | 0.0981 | 0.0588 | -3.926 | -0.4558 | [-1.0000, +0.3258] | [-0.8665, +0.1020] |
| spread x 0.12-0.15 | 83 | 15 | 0.1382 | 0.0723 | -6.590 | -0.5122 | [-0.8835, -0.2604] | [-0.9165, -0.0423] |
| total x 0.03-0.05 | 89 | 13 | 0.0427 | 0.0000 | -4.270 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| total x 0.06-0.08 | 285 | 15 | 0.0698 | 0.0632 | -0.660 | -0.2081 | [-0.5816, +0.0716] | [-0.5921, +0.2495] |
| total x 0.09-0.11 | 481 | 15 | 0.1004 | 0.0832 | -1.723 | -0.2467 | [-0.5499, +0.0387] | [-0.5207, +0.0483] |
| total x 0.12-0.15 | 459 | 15 | 0.1366 | 0.1329 | -0.370 | -0.0935 | [-0.3792, +0.1373] | [-0.3404, +0.1782] |

Overall ask bands, Design B OOS:

| Ask band | n | dates | mean ask | mean hit | gross edge (pp) | post-fee ROI (CI date) |
|---|---:|---:|---:|---:|---:|---|
| 0.03-0.05 | 335 | 15 | 0.0399 | 0.0060 | -3.397 | -0.8805 [-1.0000, -0.6972] |
| 0.06-0.08 | 404 | 15 | 0.0699 | 0.0619 | -0.802 | -0.2255 [-0.4627, -0.0221] |
| 0.09-0.11 | 572 | 15 | 0.1001 | 0.0804 | -1.972 | -0.2698 [-0.5852, +0.0395] |
| 0.12-0.15 | 573 | 15 | 0.1369 | 0.1187 | -1.822 | -0.1921 [-0.4226, -0.0121] |

- Every price-band cell (market x band and overall) has a 95% CI lower bound <= 0 and ROI-ledger q=1.0. The small `moneyline x 0.06-0.08` cell (n=22) has a positive point ROI but its CI spans zero and it is not edge.

## 4. Feature discovery (new candidate variables, strict WF OOS + BH/Holm)

| Feature | Description | OOS n / dates | Coverage | ΔBrier (CI date) | p_two | ΔLog-loss (CI date) | p_two | n_take | take ROI (CI date) | placebo p |
|---|---|---:|---:|---|---:|---|---:|---:|---|---:|
| model_edge_over_ask | Kalshi NCAAB shadow model_p (NO probability) minus real NO ask at fixed T-60 (shadow-model edge over ask) | 1345 / 15 | 0.752 | -0.000017 ([-0.0006, +0.0008]) | 0.9594 | +0.000679 ([-0.0019, +0.0053]) | 0.6743 | 91 | -0.0847 [-0.5067, +0.4048] | 0.2450 |
| log_volume | log1p(volume) at fixed T-60 (market participation / liquidity) | 1884 / 15 | 1.000 | -0.001810 ([-0.0031, -0.0005]) | 0.0040 | -0.006739 ([-0.0116, -0.0020]) | 0.0040 | 302 | -0.5708 [-0.7307, -0.3557] | 1.0000 |
| log_open_interest | log1p(open_interest) at fixed T-60 (open interest / liquidity) | 1884 / 15 | 1.000 | -0.001649 ([-0.0028, -0.0005]) | 0.0048 | -0.006266 ([-0.0107, -0.0019]) | 0.0040 | 295 | -0.5652 [-0.7281, -0.3411] | 1.0000 |
| mtt_dev_abs | abs(minutes_to_tip - 60) at fixed T-60 (snapshot timing precision / quote age) | 1884 / 15 | 1.000 | -0.000081 ([-0.0003, +0.0001]) | 0.4275 | -0.000305 ([-0.0014, +0.0006]) | 0.5091 | 193 | -0.2142 [-0.5090, +0.1241] | 0.5298 |
| team_rest_days | mean days since either team's previous NCAAB game in the Dec-2026 quote log (schedule / fatigue) | 1811 / 15 | 0.774 | -0.000113 ([-0.0003, +0.0001]) | 0.2763 | -0.000554 ([-0.0019, +0.0008]) | 0.3811 | 10 | -0.3007 [-1.0000, +0.6854] | 0.4238 |
| line_vs_mode_dist | abs(line - modal line for event/market) at fixed T-60 (line-ladder geometry; NaN on moneyline) | 1748 / 15 | 0.934 | -0.000089 ([-0.0002, +0.0001]) | 0.2392 | -0.000191 ([-0.0011, +0.0007]) | 0.6795 | 38 | +0.1667 [-0.2138, +0.5504] | 0.1060 |

- Feature interpretation: no new candidate improves OOS Brier/log-loss (positive Δ = candidate better). `log_volume` and `log_open_interest` significantly worsen calibration (BH q<=0.05, fail Holm). The best feature take cell (`line_vs_mode_dist`, n_take=38 over 7 dates, ROI +0.1667, CI [-0.2138, +0.5504], placebo p=0.1060) has a CI spanning zero and fails the n>=50 and >=15-date gates. Prediction-ledger significant entries are calibrated downward shifts vs raw ask (`p_comp_mid`) and worsening liquidity features, not ROI/edge.

- Prediction-test multiplicity ledger: 68 tests (feature Brier/log-loss + model comparisons); BH q<=0.05 count=8, Holm<=0.05 count=1, min BH q=0.027194561087782444, min Holm=0.027194561087782444.
- ROI-cell multiplicity ledger: 40 tests (selection takes + price-band cells + historical proxy); BH q<=0.05 count=0, Holm<=0.05 count=0, min BH q=1.0, min Holm=1.0.

## 5. Historical NCAAB low-ask NO walk-forward and parent forward replication

- **Historical WF (book_game_contract proxy; 2024-25 -> 2025-26; 2023-24 absent):** n_train=744 (115 dates), n_test=874 (126 dates, 874 games); train mean ask=0.1007 / hit=0.0349; fitted delta_hat=-0.06575, lambda=1.0916; test mean ask=0.1023 / hit=0.0458; raw Brier=0.04620 / log-loss=0.20036; p_shift Brier=0.04312 / log-loss=0.17962; n_take=0; max edge=-2.767 pp; all-row proxy post-fee ROI=-0.5924 [-0.7080, -0.4688] (date), [-0.7059, -0.4636] (game). book_game_contract is real-vig book proxy, not a Kalshi real ask; no real-ask ROI/EDGE claim.
- **Parent forward low-ask NO replication (real kalshi_ask, 28 rows, 14 ET dates, Nov-Dec 2026, not fixed-T60):** n=28, mean ask=0.1243, mean hit=0.0000, gross edge=-12.429 pp, n_take=0, all-row post-fee ROI=-1.0000 [-1.0000, -1.0000].

## 6. Interpretation, gates, and next branches

1. **Why it missed:** The frozen DISC-012 shift moves fair probability by only 0.545pp, while the exact Kalshi taker fee is 1.00 cent (100bp) on every ask in [0.03, 0.15]; any edge>fee rule therefore takes zero bets under p_direct, p_comp_ask and p_comp_mid. The realized low-ask NO hit rate (8.17%) is below the mean real NO ask (9.60%), so low-ask NO is overpriced before fees (gross -1.43pp); all-row post-fee ROI is deeply negative with both date- and game-clustered 95% CIs below zero. The Kalshi shadow model selection cell with n_take=310 over 15 Design B OOS dates returned negative fee-adjusted ROI and loses on Brier/logloss to Kalshi mid and ask; no new feature candidate improves OOS calibration or passes the fee-clearing ROI gates (the only positive feature take point, line_vs_mode_dist n=38 over 7 dates, has a CI spanning zero and placebo p=0.106).
2. **Gate check:** primary `p_comp_ask` selected n_take=0 (<50), Design B OOS dates=15 (>=15) / fixed test dates=11 (<15), all-row post-fee ROI=-0.2813 with CI lower=-0.4836 (not >0), ROI ledger BH/Holm not significant (all ROI-cell q=1.0). On point Brier/log-loss `p_comp_ask` beats Kalshi mid and B1_market_close (downward shift is better calibrated because low-ask NO is overpriced), but the differences have 95% CIs spanning zero (vs mid p=0.909/0.456; vs B1 subset n=65 p=0.118/0.056, B1 coverage partial); the calibration gain is not fee-tradeable. EDGE gate=False, DEPLOYABLE_FIX gate=False.
3. **Strongest counterargument acknowledged:** At 3-15c NO asks the exact taker fee is always 1 cent (6.7-33% of stake), and the frozen DISC-012 shift is only -0.545pp on every leg: even the most favorable YES-overpricing complement gives fair NO = no_bid + 0.545pp, which is below the NO ask whenever the spread exceeds 0.545pp (real 1-5c spreads), so p_shift - ask <= +0.045pp < 1.00pp fee. The realized low-ask NO hit rate is also below ask (overpriced, not underpriced).
4. **Two next branches:**
   - (1) Do not buy NO at 3-15c as a taker on this prior shift; if testing low-ask NO, model maker/limit fills with FBQ-400's fill-conditional adverse-selection simulator against research/freebuff_runs/fbq404_work/shadow_sim.parquet (shadow_quotes.db is empty/offloaded), because the 1c taker fee alone is 7-33% of stake at these prices.
   - (2) Test the inverse direction or a larger-shift regime with real-vig consensus: buy YES favorites only when an independently validated model shows >=2pp edge over ask (to clear the 1c fee after spread) across >=15 settled ET dates, or trade 20-50c NO where the fee is <=6.7% of stake and favorite-longshot bias is weaker.
5. **Confidence:** high: the frozen prior shift can add at most +0.545pp to fair NO, below the always-$0.01 taker fee (100bp) at every 3-15c ask; realized low-ask NO hit rate (8.17%) is below the mean real ask (9.60%) before any fee, and every fee-adjusted ROI cell has a clustered 95% CI lower bound <= 0 (all but tiny non-significant positive points with CI spanning zero).

## 7. Reproduction and hygiene

- Script: `research/freebuff_runs/fbq931_prob_ncaab_prior_shift_no_side_low_asks.py` (local lightweight DuckDB prep + NumPy/SciPy/sklearn analysis; prints compact JSON/Markdown summary).
- Metrics JSON: `research/freebuff_runs/fbq931_prob_ncaab_prior_shift_no_side_low_asks.json`.
- No OOS prediction CSV kept because verdict is not EDGE or DEPLOYABLE FIX; no raw prediction dump written; no intermediate parquet/csv dumps kept; shared input parquets untouched.
- No tracked report overwritten (new versioned filenames only); MASTER_FINDINGS.md append only; no git commit or push; no SQLite opened; no live process, recorder, port 8787, forever2.sh, or credential touched.
