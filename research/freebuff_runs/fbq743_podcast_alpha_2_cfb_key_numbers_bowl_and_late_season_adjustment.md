# FBQ-743: Podcast Alpha #2 - CFB Key Numbers: Bowl & Late-Season Margin Distribution Adjustment

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; zero live wiring; zero bets/orders/APIs/secrets; no SQLite writes; no git commit/push.

## 1. Objective & Hypothesis
Test whether NCAAF bowl and late-season (Nov-Jan) games have a heavier tail dispersion and shifted key-number push mass (3, 7, 10, 14) relative to regular-season CFB, and whether any resulting alt-spread adjustment beats B1_market_close and 2026-27 Kalshi asks on OOS calibration and post-ceil-fee taker ROI.

## 2. Data Audit & Fail-Closed Gates (CoS-064 Guardrails)
- Local CFB outcomes/closing lines: `data/raw/cfb/games.jsonl` rows=336, scored=309, seasons={'2026': 336}. Historical multi-season raw data present=False. F1/F2 fixed split (2023-24 -> 2024-25 -> 2025-26) is **NOT AVAILABLE** locally; fail-closed.
- `odds_hist.db (?mode=ro)` tables=['events', 'prop_lines', 'ledger', 'runs'], events by sport={'basketball_nba': 3632, 'icehockey_nhl': 2633, 'americanfootball_nfl': 1010}, CFB events=0.
- `quote_time_log`: total rows=3062766, CFB rows=0, CFB PT/ET dates=0; series=['KXNCAAMBTOTAL', 'KXNCAAMBSPREAD', 'KXNBA3PT', 'KXNBAREB', 'KXNBAPTS', 'KXNBASPREAD', 'KXNBAAST', 'KXNBATOTAL', 'KXNHLPTS', 'KXNCAAMBGAME', 'KXNHLTOTAL', 'KXNFLSPREAD', 'KXNFLTOTAL', 'KXNHLSPREAD', 'KXNHLGAME', 'KXNBAGAME', 'KXNFLGAME'].
- `results.jsonl`: rows=31540, CFB tickers=0. **F3 coverage gate FAIL** (0 ET dates < 15; 0 legs < 23k; quote_time_log/results.jsonl has no CFB).
- ET slate-date alignment: every game kickoff UTC converted to America/New_York; no UTC `[:10]` slicing. Nov 28-29 excluded from all folds (n=53 games); tournament/joins used ET dates.
- Maker guardrail 3: no maker ROI/EDGE claim made. `shadow_sim.parquet` by sport={'NBA': {'rows': 5536, 'dates': 9}, 'NCAAB': {'rows': 3889, 'dates': 10}, 'NHL': {'rows': 564, 'dates': 6}}, CFB rows=0, max dates=10 (<15). `maker_fill_simulator.py` not applicable to CFB; no maker claim.
- Guardrail 1 (zero-vig synthetic ban): PASS — translated_main_fair used=0; no zero-vig synthetic rows. Single-book DraftKings closing lines and real Kalshi yes_bid/yes_ask only; not claimed as F1/F2 real-vig consensus_main.
- 07007884a SGP/RFQ guardrail: PASS — single-leg KXNCAAFSPREAD only; no nth-root smearing or naive pA*pB.

## 3. Empirical Key-Number Push Mass & Dispersion (Available 2026 Data, Non-Promotable)
- REG (ET <= 2026-11-27, Nov28-29 excluded) n=225 games / 23 ET dates; BOWL (ET >= 2026-12-12) n=21 games / 9 ET dates. BOWL dates=['2026-12-12', '2026-12-15', '2026-12-16', '2026-12-18', '2026-12-19', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24'].

| regime | n | mean_abs_margin | sd_resid | P(|m|=3) | P(|m|=7) | P(|m|=10) | P(|m|=14) | P(key) | tail>=21 | line_key_share |
|---|---|---|---|---|---|---|---|---|---|---|
| REG | 225 | 15.34 | 15.78 | 0.0844 | 0.0933 | 0.0311 | 0.0444 | 0.2533 | 0.3289 | 0.1911 |
| BOWL | 21 | 16.19 | 15.56 | 0.0476 | 0.0000 | 0.0952 | 0.0476 | 0.1905 | 0.3333 | 0.1905 |

Formal empirical tests (BOWL - REG, game/ET-date clustered bootstrap 95% CI, q_BH/q_Holm):

| id | delta | CI | p | q_BH | q_Holm |
|---|---|---|---|---|---|
| EMP|p_abs_margin_3|event | -0.0368 | [-0.1111, +0.0794] | 0.4338 | 0.6687 | 1.0000 |
| EMP|p_abs_margin_3|et_date | -0.0368 | [-0.1023, +0.0970] | 0.5207 | 0.7282 | 1.0000 |
| EMP|p_abs_margin_7|event | -0.0933 | [-0.1333, -0.0578] | 0.0010 | 0.0079 | 0.1649 |
| EMP|p_abs_margin_7|et_date | -0.0933 | [-0.1429, -0.0667] | 0.0010 | 0.0079 | 0.1649 |
| EMP|p_abs_margin_10|event | +0.0641 | [-0.0400, +0.2114] | 0.2919 | 0.6096 | 1.0000 |
| EMP|p_abs_margin_10|et_date | +0.0641 | [-0.0455, +0.2438] | 0.6957 | 0.8630 | 1.0000 |
| EMP|p_abs_margin_14|event | +0.0032 | [-0.0667, +0.1117] | 0.9595 | 1.0000 | 1.0000 |
| EMP|p_abs_margin_14|et_date | +0.0032 | [-0.0559, +0.0889] | 0.9385 | 1.0000 | 1.0000 |
| EMP|key_any|event | -0.0629 | [-0.2311, +0.1289] | 0.4908 | 0.7103 | 1.0000 |
| EMP|key_any|et_date | -0.0629 | [-0.2444, +0.1541] | 0.5087 | 0.7236 | 1.0000 |
| EMP|mean_abs_margin|event | +0.8483 | [-4.2523, +6.3311] | 0.7896 | 0.9175 | 1.0000 |
| EMP|mean_abs_margin|et_date | +0.8483 | [-3.9775, +7.9412] | 0.8006 | 0.9238 | 1.0000 |
| EMP|tail_ge21|event | +0.0044 | [-0.1994, +0.2140] | 0.9575 | 1.0000 | 1.0000 |
| EMP|tail_ge21|et_date | +0.0044 | [-0.1786, +0.2222] | 0.9795 | 1.0000 | 1.0000 |
| EMP|mean_resid_abs_dispersion|event | +4.6670 | [-2.0456, +11.2736] | 0.1679 | 0.3958 | 1.0000 |
| EMP|mean_resid_abs_dispersion|et_date | +4.6670 | [-0.0210, +9.4922] | 0.0530 | 0.2185 | 1.0000 |
| EMP|line_key_share|event | -0.0006 | [-0.1568, +0.1867] | 0.9385 | 1.0000 | 1.0000 |
| EMP|line_key_share|et_date | -0.0006 | [-0.1478, +0.2070] | 0.9705 | 1.0000 | 1.0000 |
| EMP|main_line_push|event | -0.0357 | [-0.0893, +0.0000] | 0.2719 | 0.5826 | 1.0000 |

**Mechanism read:** The 21-game 2026 bowl sample has wide clustered CIs and cannot establish a stable bowl key-number shift or heavier tail dispersion. The only BH<=0.05 empirical cell is |margin|=7 (BOWL 0/21 vs REG 21/225=9.33%, difference -9.33pp, game-clustered CI [-13.33,-5.78]pp, q_BH=0.0079, q_Holm=0.165), which does not clear Holm and is a one-season descriptive difference with zero OOS model or ROI gain. No key-number cell clears both global BH and Holm. Strongest counterargument: this is one season with low bowl power and no historical out-of-sample bowl training, so any apparent shift is consistent with sampling noise; fail-closed to NO EDGE.

## 4. Available-Data Discrete Margin PMF Diagnostics vs B1_market_close
Baseline B1_market_close = closing-spread location + training empirical residual histogram by line fraction (0.0/0.5) with 3% discrete-normal tail prior. Variants tilt location/scale using pregame features; CREATIVE adds rest_diff, pace_total, turnover_diff. All diagnostics are one-season and non-promotable (required F1/F2 missing).

### D1_late_regular (train n=138 through 2026-11-14 -> test n=87, 2026-11-15..2026-11-27, alt legs=2391)

| variant | n_legs | brier | brier_B1 | d_brier | d_logloss | d_brier CI(gid) |
|---|---|---|---|---|---|---|
| LOC | 2391 | 0.17111 | 0.15037 | +0.02075 | +0.04637 | [+0.01268, +0.02956] |
| SCALE | 2391 | 0.14985 | 0.15037 | -0.00052 | -0.00077 | [-0.00383, +0.00280] |
| FULL | 2391 | 0.17410 | 0.15037 | +0.02373 | +0.05642 | [+0.01372, +0.03397] |
| CREATIVE | 2391 | 0.17894 | 0.15037 | +0.02857 | +0.08138 | [+0.01289, +0.04534] |

### D2_bowl_transfer (train n=225 through 2026-11-27 -> test n=21, 2026-12-12..2026-12-24, alt legs=574)

| variant | n_legs | brier | brier_B1 | d_brier | d_logloss | d_brier CI(gid) |
|---|---|---|---|---|---|---|
| LOC | 574 | 0.17085 | 0.16538 | +0.00548 | +0.01538 | [-0.00679, +0.01658] |
| SCALE | 574 | 0.16204 | 0.16538 | -0.00333 | -0.01332 | [-0.01129, +0.00367] |
| FULL | 574 | 0.18187 | 0.16538 | +0.01649 | +0.04043 | [-0.00275, +0.03503] |
| CREATIVE | 574 | 0.19713 | 0.16538 | +0.03175 | +0.08270 | [+0.00836, +0.05820] |

- Diagnostic cells matching both folds with CI>0 and BH<=0.05: 0. Diagnostic score tests (all folds) total=56.

## 5. Real Kalshi KXNCAAFSPREAD Bowl-Ladder Diagnostic (Not Official F3)
- Coverage: 617 real pregame legs / 21 games / 9 ET dates (2026-12-12..2026-12-24); raw ladder passes=353 in 16 files; matched completed events=21/47; valid tight pregame tickers=617; avg spread=0.013, median minutes to tip=74.0.
- Source is `research/ncaaf_specialist/ladder_log/` (real Kalshi public API yes_bid/yes_ask), NOT `quote_time_log`+`results.jsonl`. Official F3 gate FAILS (9 ET dates < 15; legs << 23k). This section is a supplementary diagnostic only; no promotion claim.

| variant | n | games | dates | brier | brier_B1 | d_brier | d_logloss | brier_mid | d_brier_vs_mid | d_logloss_vs_mid |
|---|---|---|---|---|---|---|---|---|---|---|
| B1 | 617 | 21 | 9 | 0.17477 | 0.17477 | +0.00000 | +0.00000 | 0.17116 | +0.00361 | +0.01147 |
| LOC | 617 | 21 | 9 | 0.18045 | 0.17477 | +0.00568 | +0.01679 | 0.17116 | +0.00929 | +0.02826 |
| SCALE | 617 | 21 | 9 | 0.17391 | 0.17477 | -0.00086 | -0.00465 | 0.17116 | +0.00275 | +0.00682 |
| FULL | 617 | 21 | 9 | 0.19073 | 0.17477 | +0.01596 | +0.04300 | 0.17116 | +0.01957 | +0.05447 |
| CREATIVE | 617 | 21 | 9 | 0.20250 | 0.17477 | +0.02773 | +0.07653 | 0.17116 | +0.03134 | +0.08800 |

### Real-ask taker ROI arms (exact ceil 0.07 fee; spread<=0.05)

| arm | n | games | dates | avg_price | hit_rate | roi_post_fee | CI_gid | CI_date | q_BH(gid) |
|---|---|---|---|---|---|---|---|---|---|
| KAL_ROI|B1|all_ask|yes | 617 | 21 | 9 | 0.314 | 0.353 | +6.73% | [-17.90%, +29.53%] | [-16.89%, +29.91%] | 0.7879 |
| KAL_ROI|B1|all_ask|no | 617 | 21 | 9 | 0.699 | 0.647 | -9.66% | [-20.65%, +1.80%] | [-21.08%, +1.86%] | 0.2835 |
| KAL_ROI|B1|all_ask|edge | 326 | 21 | 9 | 0.395 | 0.387 | -6.27% | [-35.74%, +25.66%] | [-34.56%, +24.06%] | 0.8450 |
| KAL_ROI|B1|35_70|yes | 203 | 21 | 9 | 0.488 | 0.567 | +11.43% | [-18.49%, +39.55%] | [-11.82%, +39.10%] | 0.6820 |
| KAL_ROI|B1|35_70|no | 224 | 21 | 9 | 0.560 | 0.491 | -15.30% | [-38.95%, +8.36%] | [-38.73%, +6.30%] | 0.4512 |
| KAL_ROI|B1|35_70|edge | 124 | 21 | 9 | 0.526 | 0.548 | +0.35% | [-38.80%, +34.91%] | [-41.43%, +37.32%] | 1.0000 |
| KAL_ROI|B1|75_90|yes | 18 | - | - | - | - | skipped skipped_n<20 | - | - | - |
| KAL_ROI|B1|75_90|no | 229 | 21 | 9 | 0.828 | 0.795 | -5.62% | [-18.52%, +6.00%] | [-16.44%, +6.05%] | 0.6278 |
| KAL_ROI|B1|75_90|edge | 28 | 11 | 6 | 0.820 | 0.857 | +2.61% | [-16.28%, +20.16%] | [-11.07%, +19.12%] | 0.8946 |
| KAL_ROI|FULL|all_ask|yes | 617 | 21 | 9 | 0.314 | 0.353 | +6.73% | [-16.97%, +30.42%] | [-17.89%, +29.53%] | 0.7784 |
| KAL_ROI|FULL|all_ask|no | 617 | 21 | 9 | 0.699 | 0.647 | -9.66% | [-20.95%, +1.96%] | [-20.08%, +2.26%] | 0.2941 |
| KAL_ROI|FULL|all_ask|edge | 498 | 21 | 9 | 0.446 | 0.404 | -12.88% | [-41.34%, +14.66%] | [-42.71%, +15.08%] | 0.6278 |
| KAL_ROI|FULL|35_70|yes | 203 | 21 | 9 | 0.488 | 0.567 | +11.43% | [-17.94%, +38.92%] | [-11.91%, +36.27%] | 0.6687 |
| KAL_ROI|FULL|35_70|no | 224 | 21 | 9 | 0.560 | 0.491 | -15.30% | [-40.32%, +9.17%] | [-40.41%, +5.38%] | 0.5057 |
| KAL_ROI|FULL|35_70|edge | 175 | 21 | 9 | 0.528 | 0.474 | -13.41% | [-47.60%, +23.36%] | [-54.76%, +27.09%] | 0.6976 |
| KAL_ROI|FULL|75_90|yes | 18 | - | - | - | - | skipped skipped_n<20 | - | - | - |
| KAL_ROI|FULL|75_90|no | 229 | 21 | 9 | 0.828 | 0.795 | -5.62% | [-18.40%, +6.50%] | [-15.75%, +6.69%] | 0.6480 |
| KAL_ROI|FULL|75_90|edge | 74 | 18 | 8 | 0.825 | 0.824 | -1.85% | [-25.62%, +15.43%] | [-22.58%, +14.79%] | 0.9928 |
| KAL_ROI|CREATIVE|all_ask|yes | 617 | 21 | 9 | 0.314 | 0.353 | +6.73% | [-16.93%, +28.96%] | [-17.74%, +29.27%] | 0.7510 |
| KAL_ROI|CREATIVE|all_ask|no | 617 | 21 | 9 | 0.699 | 0.647 | -9.66% | [-20.72%, +1.25%] | [-20.34%, +1.99%] | 0.2835 |
| KAL_ROI|CREATIVE|all_ask|edge | 474 | 21 | 9 | 0.440 | 0.354 | -22.52% | [-51.27%, +7.64%] | [-43.34%, -7.52%] | 0.3953 |
| KAL_ROI|CREATIVE|35_70|yes | 203 | 21 | 9 | 0.488 | 0.567 | +11.43% | [-18.39%, +37.48%] | [-12.33%, +39.49%] | 0.6820 |
| KAL_ROI|CREATIVE|35_70|no | 224 | 21 | 9 | 0.560 | 0.491 | -15.30% | [-38.99%, +9.19%] | [-38.91%, +5.37%] | 0.4992 |
| KAL_ROI|CREATIVE|35_70|edge | 173 | 21 | 9 | 0.528 | 0.439 | -19.90% | [-56.99%, +16.92%] | [-44.10%, -2.80%] | 0.6096 |
| KAL_ROI|CREATIVE|75_90|yes | 18 | - | - | - | - | skipped skipped_n<20 | - | - | - |
| KAL_ROI|CREATIVE|75_90|no | 229 | 21 | 9 | 0.828 | 0.795 | -5.62% | [-18.75%, +6.48%] | [-16.49%, +5.77%] | 0.6564 |
| KAL_ROI|CREATIVE|75_90|edge | 67 | 19 | 9 | 0.825 | 0.746 | -11.10% | [-36.12%, +9.27%] | [-30.43%, +5.23%] | 0.6278 |

- No real-ask ROI arm passed the promotion gate (positive game+date-clustered CI and global BH<=0.05).
- No maker ROI or |Delta_AS| claim is made (guardrail 3; shadow_sim has 0 CFB rows, 10 dates<15).

## 6. Multiplicity, Frozen Evaluator & Blind Recompute
- Global formal tests=165; BH<=0.05=29; Holm<=0.05=0. All empirical, diagnostic score, Kalshi score and ROI tests are in one global family.
- frozen_evaluator on diagnostic Kalshi bowl panel rows=617: variant=DIAG_KALSHI_BOWL_CREATIVE, metrics={"n": 617, "brier": 0.20250101029607484, "brier_model": 0.20250101029607484, "brier_market": 0.17024781199351702, "brier_skill_vs_market": -0.18944853343422707, "log_loss": 0.6015788159618448, "ece_10bin": 0.059438824980271775, "roi_pre_fee": 0.020584793911182682, "roi_post_fee": -0.030901508444089263, "hit_rate": 0.353322528363047, "p_value_roi_post_fee_le0": 0.5877061469265368}.
- blind_recompute={"result": "REPRO_OK_NO_EDGE", "label_sanity": "OK", "label_sanity_code": null, "label_check": {"label_sanity": "OK", "label_sanity_code": null, "promotion": null, "n": 617, "checked": true, "corr": 0.5248280171901135, "brier": 0.17024781199351702, "brier_inverse": 0.4747210696920584, "std_p_mkt": 0.19469907937088776, "diagnostic": "label sanity OK: n=617, corr(p_mkt, y)=0.524828, brier(p_mkt, y)=0.170248, brier(1 - p_mkt, y)=0.474721", "groups": []}, "reproduction_ok": true, "promotion_edge": "FAIL", "brier_skill_vs_market": -0.18944853343422707, "tol": 0.01, "n_recomputed": 617, "split": {"s (reproduction only; no promotion claimed).

## 7. Verdict & Why
- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).
- Gate failures: (1) F1/F2 fixed multi-season CFB data absent locally; (2) F3 quote_time_log/results.jsonl CFB coverage 0 ET dates / 0 legs (<15 dates, <23k legs); (3) Kalshi bowl-ladder diagnostic 9 ET dates / 617 legs (<15 dates, <23k legs) and not the required F3 source; (4) no diagnostic variant beat B1_market_close in both folds and no real-ask taker ROI arm passed both-cluster positive CI plus global BH/Holm.
- This matches the fail-closed rule: if CIs cross 0 or the F3 coverage gate (<15 ET dates) fails, verdict is NO EDGE. The hypothesis remains untestable at promotion quality on local data.

## 8. Artifacts
- Script: `fbq743_podcast_alpha_2_cfb_key_numbers_bowl_and_late_season_adjustment.py`; Metrics: `fbq743_podcast_alpha_2_cfb_key_numbers_bowl_and_late_season_adjustment.json`; Report: `fbq743_podcast_alpha_2_cfb_key_numbers_bowl_and_late_season_adjustment.md`; OOS diagnostic panel: `fbq743_podcast_alpha_2_cfb_key_numbers_bowl_and_late_season_adjustment_preds.csv` (rows=617, promotion_eligible=0); 5-line verified summary appended to `MASTER_FINDINGS.md`.
