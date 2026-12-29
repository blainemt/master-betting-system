# FBQ-810: EE all-sport boosters T3 — NBA live Q3/Q4 cushion boosters on game totals and spreads (lead size, remaining possessions, foul/overtime veto)

Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, zero SQLite writes. Generated: 2026-12-27T11:27:46Z

**Verdict: INCONCLUSIVE (fail-closed)**.
EDGE=False, DEPLOYABLE_FIX=False. F1=INCONCLUSIVE, F2=INCONCLUSIVE, F3=SIGNAL_NOT_CERTIFIED_F1F2_ABSENT. F1/F2 required fixed-split 2023-24/2024-25 NBA game-state PBP is absent locally (offloaded), and no historical live Kalshi cushion quotes exist; F3 has 16 ET dates of state-joined cushion legs and 16 ET dates of live quotes, and is evaluated independently below.

## 0. Strongest counterargument first

Live Kalshi asks on near-decided Q3/Q4 games are likely efficient; the parent live model found asks >=0.75 well calibrated (hit 0.890 vs ask 0.889), and required fixed F1/F2 game-state PBP seasons (2023-24, 2024-25) are absent locally so the dual-baseline historical gate cannot be certified. Cushion cells must beat Kalshi mid after exact fees with clustered CIs and BH q<=0.05, a high bar for 94c legs that pay ~1c fee.

## 1. Data, fixed split and guardrails

- **Live states:** `research/live_game/capture/2026-12-*.jsonl` live_state_v1 NBA snapshots (capture events=109); state used for leg evaluation reconstructed as-of quote time from the same ESPN PBP summaries (`data/raw/nba_v2/summary/*.json`, forward `espn_summary`), with capture cross-check fields where present. No live process touched.
- **Live prices:** Dec-2026 NBA KXNBATOTAL/KXNBASPREAD candle-grid rows (6 files) plus joined_ladder NBA batches for Dec 9-13 (bid/ask both sides). Real Kalshi asks only; spread<=0.06, exact ceil taker fee, ET slate_date from game start UTC. translated_main_fair rows used=0.
- **F3 coverage:** live quote ET dates=16 ['2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26']; cushion-leg ET dates=16 ['2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26']; cushion games=109, cushion legs=1638, veto_all cushion legs=655; 15-date gate live quotes=True, cushion=True.
- **Global F3 quote_time_log/results audit:** quote_time_log rows=3125146 tickers=69693 sport-dates UTC=23 ts=[2026-12-03T06:18:05+00:00,2026-12-27T05:42:55+00:00]; results.jsonl rows=31540 settled-date-keys=24.
- **Fixed split:** F1 train 2023-24 -> test 2024-25 = INCONCLUSIVE (no local game-state PBP for 2023-24/2024-25); F2 train 2023-24+2024-25 -> test 2025-26 = INCONCLUSIVE (same); F3 2026-27 YTD Dec-2026 live real asks = evaluated with frozen 2025-26 prior-season logistic fit + Kalshi mid baseline. Nov 28-29 excluded; zero train/test gid overlap in available folds.
- **Historical PBP panel:** 2025-26 summary_slim states=4864 games=1216 dates=164; 2026-27 raw/espn states=1492 games=373 dates=52. Outcome-only base rates; no historical live price substitute exists.
- **Guardrails:** exact ceil taker fee ceil(7*p*(1-p)*100)/100; real Kalshi asks; spread<=0.06; state age<=180s; paid feeds unused; no maker-ROI claim (shadow_sim audit rows=9989, dates=10, has_nba_totals=False, shadow_quotes.db bytes=0); SQLite writes=0.

## 2. Mechanism and definitions

- Decision states: start of Q3 (sec_rem 1380-1440), mid-Q3 6:00 left (1020-1140), start of Q4 (660-720), Q4 6:00 (300-420). One live snapshot per game/bucket closest to target clock.
- Pace projection: `proj_total = total * 2880 / max(2880 - sec_rem, 1)` (live proportional pace, strictly causal).
- Cushion legs: TOTAL NO (under) with `line - proj_total >= 10`; SPREAD leading-team YES with `current_lead + line >= 10` (line = -floor_strike). Side ask 85-98c.
- Vetoes: stale/wide (state_age>180s or ask-bid spread>0.06); foul-bonus (either team current-period fouls >=5); close/OT risk (|margin_home|<=8); veto_all = base quality & no bonus & no close.

## 3. Historical outcome-only base rates (no live prices; F1/F2 INCONCLUSIVE)

| season | panel | n_legs | hit_all | hit_q3_start | hit_q3_mid | hit_q4_start | hit_q4_6 |
|---|---|---|---|---|---|---|---|
| 2025-26 | TOTAL_NO_d10 | 4864 | 0.8226 | 0.7303 | 0.8018 | 0.8684 | 0.8898 |
| 2025-26 | SPREAD_LEAD_d10 | 2200 | 0.8623 | 0.8132 | 0.8182 | 0.8637 | 0.9333 |
| 2026-27 | TOTAL_NO_d10 | 1492 | 0.7976 | 0.7158 | 0.7641 | 0.8418 | 0.8686 |
| 2026-27 | SPREAD_LEAD_d10 | 638 | 0.8542 | 0.7836 | 0.82 | 0.8563 | 0.9333 |

- Base rates are outcome-only synthetic cushion legs at distance d=10 from the live pace projection (TOTAL NO) and lead-10 spread threshold (leading YES). They do not carry live ask/mid prices, so no F1/F2 B1_market_close comparison or ROI claim is made; F1/F2 remain INCONCLUSIVE by the fixed split.

## 4. F3 Dec-2026 cushion cells (booster accounting; real asks, exact ceil fee)

| kind | veto | n | games | ET dates | hit | ask | mid | hit-ask | hit-mid | fee | ROI/$1 | P/L $ | stake $ | blowup |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TOT_NO | unfiltered | 1318 | 91 | 15 | 0.9674 | 0.9387 | 0.9309 | 0.0287 | 0.0365 | 0.01 | 0.0197 | 24.59 | 1250.41 | 0.0326 |
| TOT_NO | base | 1296 | 91 | 15 | 0.9668 | 0.9389 | 0.9314 | 0.0279 | 0.0354 | 0.01 | 0.0188 | 23.18 | 1229.82 | 0.0332 |
| TOT_NO | no_bonus | 1100 | 86 | 15 | 0.9645 | 0.9388 | 0.9311 | 0.0258 | 0.0334 | 0.01 | 0.0166 | 17.34 | 1043.66 | 0.0355 |
| TOT_NO | no_close | 487 | 58 | 14 | 0.9589 | 0.9429 | 0.9359 | 0.016 | 0.023 | 0.01 | 0.0063 | 2.94 | 464.06 | 0.0411 |
| TOT_NO | veto_all | 404 | 50 | 14 | 0.9604 | 0.9421 | 0.9351 | 0.0183 | 0.0253 | 0.01 | 0.0087 | 3.34 | 384.66 | 0.0396 |
| SPR_LEAD | unfiltered | 320 | 52 | 14 | 0.9437 | 0.9309 | 0.9255 | 0.0128 | 0.0182 | 0.01 | 0.003 | 0.9 | 301.1 | 0.0563 |
| SPR_LEAD | base | 316 | 52 | 14 | 0.943 | 0.9309 | 0.9255 | 0.0121 | 0.0175 | 0.01 | 0.0023 | 0.67 | 297.33 | 0.057 |
| SPR_LEAD | no_bonus | 251 | 46 | 14 | 0.9602 | 0.9287 | 0.9233 | 0.0314 | 0.0368 | 0.01 | 0.0228 | 5.38 | 235.62 | 0.0398 |
| SPR_LEAD | no_close | 316 | 52 | 14 | 0.943 | 0.9309 | 0.9255 | 0.0121 | 0.0175 | 0.01 | 0.0023 | 0.67 | 297.33 | 0.057 |
| SPR_LEAD | veto_all | 251 | 46 | 14 | 0.9602 | 0.9287 | 0.9233 | 0.0314 | 0.0368 | 0.01 | 0.0228 | 5.38 | 235.62 | 0.0398 |
| ALL | unfiltered | 1638 | 109 | 16 | 0.9628 | 0.9372 | 0.9299 | 0.0256 | 0.0329 | 0.01 | 0.0164 | 25.49 | 1551.51 | 0.0372 |
| ALL | base | 1612 | 109 | 16 | 0.9622 | 0.9374 | 0.9303 | 0.0248 | 0.0319 | 0.01 | 0.0156 | 23.85 | 1527.15 | 0.0378 |
| ALL | no_bonus | 1351 | 101 | 16 | 0.9637 | 0.9369 | 0.9297 | 0.0268 | 0.0341 | 0.01 | 0.0178 | 22.72 | 1279.28 | 0.0363 |
| ALL | no_close | 803 | 76 | 16 | 0.9527 | 0.9382 | 0.9318 | 0.0145 | 0.0209 | 0.01 | 0.0047 | 3.61 | 761.39 | 0.0473 |
| ALL | veto_all | 655 | 65 | 16 | 0.9603 | 0.937 | 0.9306 | 0.0233 | 0.0297 | 0.01 | 0.0141 | 8.72 | 620.28 | 0.0397 |

### By decision bucket (ALL cushion kinds)

| bucket | veto | n | games | ET dates | hit | ask | hit-ask | ROI/$1 | blowup |
|---|---|---|---|---|---|---|---|---|---|
| q3_start | base | 226 | 31 | 12 | 0.9912 | 0.9293 | 0.0619 | 0.0552 | 0.0088 |
| q3_start | veto_all | 105 | 13 | 7 | 0.981 | 0.9258 | 0.0551 | 0.0482 | 0.019 |
| q3_mid | base | 623 | 85 | 16 | 0.9535 | 0.9329 | 0.0206 | 0.0112 | 0.0465 |
| q3_mid | veto_all | 278 | 34 | 15 | 0.9317 | 0.9303 | 0.0014 | -0.0091 | 0.0683 |
| q4_start | base | 243 | 36 | 11 | 0.9506 | 0.9399 | 0.0107 | 0.0007 | 0.0494 |
| q4_start | veto_all | 115 | 18 | 10 | 0.9652 | 0.9397 | 0.0256 | 0.0164 | 0.0348 |
| q4_6 | base | 520 | 93 | 16 | 0.9654 | 0.9451 | 0.0203 | 0.0108 | 0.0346 |
| q4_6 | veto_all | 157 | 37 | 10 | 0.9936 | 0.9545 | 0.0392 | 0.0302 | 0.0064 |

### Price-matched placebo cells (same market/band, non-cushion)

| cell | n | games | ET dates | hit | ask | hit-ask | ROI/$1 | blowup |
|---|---|---|---|---|---|---|---|---|
| TOT_NO_cushion_veto_all | 404 | 50 | 14 | 0.9604 | 0.9421 | 0.0183 | 0.0087 | 0.0396 |
| TOT_NO_placebo_veto_all | 105 | 36 | 14 | 0.9143 | 0.9045 | 0.0098 | -0.0002 | 0.0857 |
| SPR_LEAD_cushion_veto_all | 251 | 46 | 14 | 0.9602 | 0.9287 | 0.0314 | 0.0228 | 0.0398 |
| SPR_placebo_veto_all | 127 | 48 | 14 | 0.8976 | 0.8923 | 0.0054 | -0.0051 | 0.1024 |
| ALL_cushion_veto_all | 655 | 65 | 16 | 0.9603 | 0.937 | 0.0233 | 0.0141 | 0.0397 |
| ALL_placebo_veto_all | 232 | 56 | 14 | 0.9052 | 0.8978 | 0.0074 | -0.0029 | 0.0948 |
| TOT_NO_cushion_base | 1296 | 91 | 15 | 0.9668 | 0.9389 | 0.0279 | 0.0188 | 0.0332 |
| TOT_NO_cushion_unfiltered | 1318 | 91 | 15 | 0.9674 | 0.9387 | 0.0287 | 0.0197 | 0.0326 |

### Veto comparison

- For each cushion kind the table above reports unfiltered -> base quality (spread/age) -> no_bonus -> no_close -> veto_all. Blowup is 1 - hit (share of losing legs). The primary TOT_NO veto_all cell is compared with the same cell unvetoed (unfiltered/base) and with the price-matched TOT_NO non-cushion placebo in the placebo table.
- Vetoed-out legs are the difference between the unvetoed and vetoed rows; the placebo table shows whether non-cushion 85-98c legs in the same market/band behave worse after fees.

## 5. New candidate variables (walk-forward OOS, BH/Holm corrected)

- Invented PBP/box variables: foul_tail_pressure (foul intensity + bonus + recent FTA/120s), shot_diet_3p_share (3PA/FGA), rotation_sub_rate (subs per 12 min), turnover_pressure (TOV per possession estimate). Live-only market microstructure variable: quote_width (ask-bid).
- Historical splits: S1 = 2025-26 chronological 70/30 by ET date (zero refit); S2 = 2025-26 full train -> 2026-27 YTD test. Strict walk-forward OOS; clustered CIs by gid and date; global BH/Holm in JSON.
| split | variable | n_train | n_test | d_Brier(aug-base) | CI_gid | CI_date | d_logloss | coef_std |
|---|---|---|---|---|---|---|---|---|
| S1_2526_chrono | foul_tail_pressure | 22239 | 11126 | 0.00041 | None | None | 0.00095 | -0.1501 |
| S1_2526_chrono | shot_diet_3p_share | 22239 | 11126 | 0.00013 | None | None | 7e-05 | -0.1398 |
| S1_2526_chrono | rotation_sub_rate | 22239 | 11126 | -9e-05 | None | None | 9e-05 | -0.1241 |
| S1_2526_chrono | turnover_pressure | 22239 | 11126 | 1e-05 | None | None | 0.00012 | -0.0252 |
| S2_2526_to_2627 | foul_tail_pressure | 33365 | 10050 | 0.00016 | None | None | 0.00063 | -0.1009 |
| S2_2526_to_2627 | shot_diet_3p_share | 33365 | 10050 | 3e-05 | None | None | -3e-05 | -0.1137 |
| S2_2526_to_2627 | rotation_sub_rate | 33365 | 10050 | -0.00011 | None | None | -0.0004 | -0.099 |
| S2_2526_to_2627 | turnover_pressure | 33365 | 10050 | -2e-05 | None | None | -7e-05 | -0.0036 |

### Within-Dec chronological split (plan step 4; earlier dates fit, later dates test, zero refit)

- Cut date=2026-12-19; train dates=9 n=797; test dates=7 n=815.
| variable/base | n_test | d_Brier | CI_gid | CI_date | d_logloss | coef_std |
|---|---|---|---|---|---|---|
| spread | 815 | 1e-05 | None | None | -2e-05 | 0.0048 |
| foul_tail_pressure | 815 | -0.00015 | None | None | 0.00338 | -0.1948 |
| shot_diet_3p_share | 815 | 0.00011 | None | None | -0.01779 | -0.3537 |
| rotation_sub_rate | 815 | 0.00076 | None | None | 0.01842 | 0.2619 |
| turnover_pressure | 815 | 0.00014 | None | None | -0.00102 | -0.141 |
| base_vs_mid | 815 | 0.00499 | None | None | 0.05992 | None |

- None of these new-variable tests replaces the dual-baseline gate; they are reported with global BH/Holm q-values in the JSON.

## 6. Score vs Kalshi mid and parent model diagnostic

- Frozen 2025-26 logistic p_model vs Kalshi mid on F3 cushion cells: see formal score tests in JSON (n_tests=98, BH q<=0.05=11, Holm q<=0.05=10, score pass cells=0, ROI pass cells=11).
- Parent frozen live model (clock_emp_v1) vs Kalshi mid on primary TOT_NO veto_all cell: n=404, brier_parent=0.0834, brier_mid=0.03619, dBrier=0.04721, CI_gid=[0.025135, 0.07293].
- `brier_skill` interpretation: to certify EDGE the candidate must beat BOTH B1_market_close (F1/F2) and Kalshi mid (F3) OOS with clustered 95% CI and BH q<=0.05 AND fee-adjusted taker ROI>0 (CI>0, n>=50). F1/F2 are INCONCLUSIVE, so EDGE=False by construction; F3 independently shows no certified dual-baseline pass.

## 7. Multiplicity, frozen evaluator, hygiene

- Formal tests=98; BH q<=0.05=11; Holm q<=0.05=10; BH-significant score tests=0; BH-significant ROI tests=11; score pass cells=[]; ROI pass cells=['ALL|q3_start|base', 'ALL|q3_start|no_bonus', 'ALL|q3_start|no_close', 'ALL|q3_start|unfiltered', 'ALL|q3_start|veto_all', 'ALL|q4_6|veto_all', 'SPR_LEAD|q4_6|no_bonus', 'SPR_LEAD|q4_6|veto_all', 'TOT_NO|q3_start|base', 'TOT_NO|q3_start|no_bonus', 'TOT_NO|q3_start|unfiltered']; new-variable pass=[]; Dec pass=[].
- frozen_evaluator: status=ok, variant=F3_LIVE_TOT_NO_CUSHION_VETO_ALL, preds_rows=404, metrics={"n": 404, "hit_rate": 0.9603960396039604, "brier": 0.25, "log_loss": 0.6931471805599452, "brier_model": 0.25, "brier_market": 0.03586188118811881, "brier_skill_vs_market": -5.971190348007344, "ece_10bin": 0.46039603960396036, "roi_pre_fee": 0.019389417266565095, "roi_post_fee": 0.00868299277283836, "roi_one_contract_post_fee": 0.00868299277283836, "p_value_roi_post_fee_le0": 0.3028485757121439}; blind_recompute=REPRO_OK_NO_EDGE.
- OOS predictions panel was emitted to the requested prediction CSV path for the frozen evaluator and then deleted because the verdict is not EDGE/DEPLOYABLE FIX (disk hygiene, deleted=True); schema is in the JSON metrics.
- Work directory temporaries were removed; no shared input parquet/csv was deleted; no existing git-tracked report was overwritten; no git commit or push; no SQLite writes; no live wiring/bets/APIs/secrets.

## 8. Artifacts

- Script: `research/freebuff_runs/fbq810_ee_t3_nba_live_q3_q4_cushion_totals_spreads.py`
- Report: `research/freebuff_runs/fbq810_ee_t3_nba_live_q3_q4_cushion_totals_spreads.md`
- Metrics: `research/freebuff_runs/fbq810_ee_t3_nba_live_q3_q4_cushion_totals_spreads.json`
- OOS prediction panel: emitted then deleted per non-winner disk hygiene (not retained; schema in metrics JSON).
- Verified 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.