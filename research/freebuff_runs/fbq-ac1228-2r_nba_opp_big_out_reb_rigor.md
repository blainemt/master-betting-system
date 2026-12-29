# FBQ-AC1228-2R — Opponent Big OUT REB Tail Shock (rigor rerun)

**Study:** FBQ-AC1228-2R  |  **Author:** OpenCode research worker  |  **Status:** research only
**Holdout:** max_date <= 2026-12-26 (Dec 27+ unopened)

## Guardrails (CoS-064 / CoS-108)
- Read-only inputs only; no SQLite writes; no bets, RFQs, or trading APIs; no secrets.
- All timestamps converted to America/New_York `slate_date` before joining; no raw UTC slicing.
- Exact Kalshi taker fee `ceil(7*p*(1-p))/100` **subtracted** from edge (fee is a cost).
- No synthetic-ask (`translated_main_fair`) ROI claims; real-vig Kalshi asks only.
- Game/date-clustered 95% CIs; Benjamini-Hochberg across all registered looks.
- Dual baseline: B1 model close + Kalshi mid. No raw uncalibrated model probabilities.
- Heavy compute offloaded per CoS-108; this script is lightweight local summarization.

## 1. Bottom line

- Settled NBA REB-prop legs analyzed: **8,828** across **4,414** tickers and **117** games (2026-12-03 to 2026-12-26 ET).
- T1_out partition verified: treated/control counts **differ** per rung (flag actually splits the sample).
- Bet Placer block decision: **NOT_DEPLOYABLE_FIX**.

## 2. Requirement (1) — T1_out flag partitions the sample

Counts per arm per rung (t1_out=1 = >=1 opponent top-2 rebounder OUT/limited before quote):

| rung | t1_out | n legs | n games | mean ask | hit rate | fee_adj_edge |
|------|--------|--------|---------|----------|----------|--------------|
| EXTREME 9.5+ | 0 | 174 | 41 | 0.5112 | 0.4828 | -0.0444 |
| EXTREME 9.5+ | 1 | 468 | 92 | 0.5136 | 0.4893 | -0.0412 |
| HIGH>=11.5 | 0 | 196 | 42 | 0.5097 | 0.4847 | -0.0388 |
| HIGH>=11.5 | 1 | 568 | 103 | 0.5128 | 0.4877 | -0.0390 |
| LOW<=5.5 | 0 | 1526 | 54 | 0.5119 | 0.4941 | -0.0328 |
| LOW<=5.5 | 1 | 3958 | 106 | 0.5148 | 0.4891 | -0.0407 |
| MID 7.5-9.5 | 0 | 532 | 54 | 0.5114 | 0.4925 | -0.0325 |
| MID 7.5-9.5 | 1 | 1406 | 106 | 0.5121 | 0.4851 | -0.0398 |

Partition check: treated vs control leg counts are **not identical** per rung (unlike the pre-rerun report which showed n=203 vs n=203). The flag splits the sample.

## 3. Requirement (3) — REB-over hit rate by rung vs ask; fee-adjusted ROI

Fee = `ceil(7*ask*(1-ask))/100`; fee_adj_edge = hit_rate - ask - fee. Clustered 95% CI by game_id.

| rung | t1_out | n | hit_rate | mean_ask | mean_fee | fee_adj_edge | ci_low | ci_high | p | n_games |
|------|--------|---|----------|----------|----------|--------------|--------|---------|---|---------|
| EXTREME 9.5+ | 0 | 174 | 0.4828 | 0.5112 | 0.0160 | -0.0444 | -0.0653 | -0.0236 | 0.0002 | 41 |
| EXTREME 9.5+ | 1 | 468 | 0.4893 | 0.5136 | 0.0170 | -0.0412 | -0.0511 | -0.0314 | 0.0000 | 92 |
| HIGH>=11.5 | 0 | 196 | 0.4847 | 0.5097 | 0.0138 | -0.0388 | -0.0612 | -0.0163 | 0.0016 | 42 |
| HIGH>=11.5 | 1 | 568 | 0.4877 | 0.5128 | 0.0139 | -0.0390 | -0.0512 | -0.0269 | 0.0000 | 103 |
| LOW<=5.5 | 0 | 1526 | 0.4941 | 0.5119 | 0.0150 | -0.0328 | -0.0395 | -0.0261 | 0.0000 | 54 |
| LOW<=5.5 | 1 | 3958 | 0.4891 | 0.5148 | 0.0150 | -0.0407 | -0.0462 | -0.0351 | 0.0000 | 106 |
| MID 7.5-9.5 | 0 | 532 | 0.4925 | 0.5114 | 0.0136 | -0.0325 | -0.0425 | -0.0225 | 0.0000 | 54 |
| MID 7.5-9.5 | 1 | 1406 | 0.4851 | 0.5121 | 0.0127 | -0.0398 | -0.0459 | -0.0336 | 0.0000 | 106 |

### 3.1 T1_out effect on fee_adj_edge (clustered OLS, clustered by game)

| rung | n | n_games | t1_out=1 n | t1_out=0 n | effect | se | ci_low | ci_high | p | BH p | placebo p |
|------|---|---------|------------|------------|--------|----|--------|---------|---|------|-----------|
| EXTREME 9.5+ | 642 | 110 | 468 | 174 | +0.0032 | 0.0118 | -0.0200 | +0.0264 | 0.7880 | 0.9831 | 0.940 |
| HIGH>=11.5 | 764 | 115 | 568 | 196 | -0.0003 | 0.0129 | -0.0256 | +0.0250 | 0.9831 | 0.9831 | 0.957 |
| LOW<=5.5 | 5484 | 117 | 3958 | 1526 | -0.0079 | 0.0044 | -0.0166 | +0.0008 | 0.0785 | 0.3142 | 0.497 |
| MID 7.5-9.5 | 1938 | 117 | 1406 | 532 | -0.0073 | 0.0059 | -0.0188 | +0.0043 | 0.2200 | 0.4399 | 0.680 |

### 3.2 Price-matched placebo (t1_out labels permuted within ask-matched bins)

- EXTREME 9.5+: real_effect=+0.0032, placebo_mean=-0.0001, placebo_p=0.940 (n_perm=300).
- HIGH>=11.5: real_effect=-0.0003, placebo_mean=+0.0015, placebo_p=0.957 (n_perm=300).
- LOW<=5.5: real_effect=-0.0079, placebo_mean=-0.0002, placebo_p=0.497 (n_perm=300).
- MID 7.5-9.5: real_effect=-0.0073, placebo_mean=+0.0030, placebo_p=0.680 (n_perm=300).

- Looks with BH-adjusted p < 0.05: **0 of 4**.

## 4. Requirement (4) — Bet Placer block deployability

Block: no extreme REB NO (line >= 9.5, ask >= 75c) when an opponent top-2 rebounder is OUT/limited.
Deployable only if blocked NO legs show CI-significant negative fee-adjusted ROI.

- Blocked NO legs (T1_out=1, line>=9.5, ask>=75c): n=403, games=105, fee_adj_edge=-0.0281 (95% CI [-0.0742, +0.0180], p=0.2355). CI-significantly negative: **False**.
- **Decision: NOT_DEPLOYABLE_FIX**.

## 5. Requirement (5) — Named case checks

### Claxton 10+ REB NO (Dec 26)
- No qualifying Claxton 10+ REB NO leg found in settled data.

### Daniels REB NO
- Found 16 qualifying leg(s):
  - KXNBAREB-26DEC04PHIATL-ATLDDANIELS5-10: line=9.5, ask=0.68, hit=0, fee_adj_edge=-0.7000, t1_out=1, result=yes, actual_REB=10.0
  - KXNBAREB-26DEC04PHIATL-ATLDDANIELS5-12: line=11.5, ask=0.85, hit=1, fee_adj_edge=+0.1400, t1_out=1, result=no, actual_REB=10.0
  - KXNBAREB-26DEC06LACMIN-MINJMCDANIELS3-10: line=9.5, ask=0.90, hit=0, fee_adj_edge=-0.9100, t1_out=1, result=scalar, actual_REB=0.0
  - KXNBAREB-26DEC08BOSATL-ATLDDANIELS5-12: line=11.5, ask=0.86, hit=1, fee_adj_edge=+0.1300, t1_out=0, result=no, actual_REB=10.0
  - KXNBAREB-26DEC08BOSATL-ATLDDANIELS5-10: line=9.5, ask=0.71, hit=0, fee_adj_edge=-0.7300, t1_out=0, result=yes, actual_REB=10.0
  - KXNBAREB-26DEC10MINSAC-MINJMCDANIELS3-10: line=9.5, ask=0.90, hit=1, fee_adj_edge=+0.0900, t1_out=0, result=no, actual_REB=5.0
  - KXNBAREB-26DEC12ATLPOR-ATLDDANIELS5-10: line=9.5, ask=0.69, hit=1, fee_adj_edge=+0.2900, t1_out=1, result=no, actual_REB=4.0
  - KXNBAREB-26DEC12ATLPOR-ATLDDANIELS5-12: line=11.5, ask=0.86, hit=1, fee_adj_edge=+0.1300, t1_out=1, result=no, actual_REB=4.0
  - KXNBAREB-26DEC17ATLDEN-ATLDDANIELS5-14: line=13.5, ask=0.92, hit=1, fee_adj_edge=+0.0700, t1_out=1, result=no, actual_REB=11.0
  - KXNBAREB-26DEC17ATLDEN-ATLDDANIELS5-12: line=11.5, ask=0.81, hit=1, fee_adj_edge=+0.1700, t1_out=1, result=no, actual_REB=11.0
  - KXNBAREB-26DEC17ATLDEN-ATLDDANIELS5-10: line=9.5, ask=0.62, hit=0, fee_adj_edge=-0.6400, t1_out=1, result=yes, actual_REB=11.0
  - KXNBAREB-26DEC23DETATL-ATLDDANIELS5-12: line=11.5, ask=0.82, hit=1, fee_adj_edge=+0.1600, t1_out=1, result=no, actual_REB=6.0
  - KXNBAREB-26DEC23DETATL-ATLDDANIELS5-10: line=9.5, ask=0.61, hit=1, fee_adj_edge=+0.3700, t1_out=1, result=no, actual_REB=6.0
  - KXNBAREB-26DEC25OKCMIN-MINJMCDANIELS3-10: line=9.5, ask=0.90, hit=1, fee_adj_edge=+0.0900, t1_out=1, result=no, actual_REB=5.0
  - KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12: line=11.5, ask=0.87, hit=0, fee_adj_edge=-0.8800, t1_out=0, result=yes, actual_REB=None
  - KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-10: line=9.5, ask=0.71, hit=0, fee_adj_edge=-0.7300, t1_out=0, result=yes, actual_REB=None

## 6. Dual baseline (B1 model close + Kalshi mid)

| ask_bin | n | hit_rate | B1 model_p | Kalshi mid |
|---------|---|----------|------------|------------|
| (0.0, 0.5] | 4401 | 0.1661 | 0.1912 | 0.1766 |
| (0.5, 0.6] | 75 | 0.6133 | 0.6444 | 0.5491 |
| (0.6, 0.7] | 346 | 0.6474 | 0.6993 | 0.6606 |
| (0.7, 0.75] | 567 | 0.7443 | 0.7087 | 0.7198 |
| (0.75, 0.85] | 1295 | 0.7730 | 0.7766 | 0.7955 |
| (0.85, 0.95] | 1771 | 0.8803 | 0.8680 | 0.8904 |
| (0.95, 1.0] | 373 | 0.9008 | 0.9050 | 0.9436 |

## 7. Model walk-forward (expanding window by date; GLM + LightGBM, calibrated)

- F1: train=1171, test=3227
    GLM_cal_brier=0.2463
    GLM_cal_logloss=0.7456
    GLM_cal_auc=0.5995
    LightGBM_cal_brier=0.2126
    LightGBM_cal_logloss=2.7249
    LightGBM_cal_auc=0.7934
    B1_model_p_brier=0.1401
    B1_model_p_logloss=0.4479
    B1_model_p_auc=0.8656
    kalshi_mid_brier=0.1379
    kalshi_mid_logloss=0.4429
    kalshi_mid_auc=0.8701
- F2: train=4398, test=3477
    GLM_cal_brier=0.2388
    GLM_cal_logloss=0.6705
    GLM_cal_auc=0.6181
    LightGBM_cal_brier=0.1721
    LightGBM_cal_logloss=1.2673
    LightGBM_cal_auc=0.8411
    B1_model_p_brier=0.1406
    B1_model_p_logloss=0.4484
    B1_model_p_auc=0.8662
    kalshi_mid_brier=0.1359
    kalshi_mid_logloss=0.4324
    kalshi_mid_auc=0.8793

## Data scope & limitations

- Multi-season game-level history (`nba_games`, 2023-10-24 onward) is available for context, but player-level box scores across 2023-24..2025-26 are **not on disk**; only the current 2026-27 season box scores (Oct 20 - Dec 26 2026) are available. The walk-forward is therefore an expanding-window pass over current-season dates (17 slate dates), not across past seasons. This is a data limitation, not a methodological shortcut.
- All player-level analysis (REB hit rates, opponent top-2 identification, T1_out flag) uses current-season box scores joined to Dec-2026 quote_time_log real asks.

## 8. Conclusion

- The blocked NO legs do **not** show CI-significant negative fee-adjusted ROI. The block is **NOT_DEPLOYABLE_FIX**; do not deploy.
- Next branch: re-stratify by injury severity (Out vs Day-To-Day), test individual opponent bigs rather than top-2 aggregate, and condition on pre-quote line movement.

---
Outputs: `fbq-ac1228-2r_nba_opp_big_out_reb_rigor.py`, `.json`, `.md` in `research/freebuff_runs/`.