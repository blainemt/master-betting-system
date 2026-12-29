# AFL-1 — First parallel Agent37 Tier 2 batch: multi-sport walk-forward calibration / edge / right-tail, Kalshi combos, Dabble

Research only. No bets placed, no live DB opened, no git push. Generated Dec 26, 2026 (PT).

## 0. Top verified findings

Candidate bar: net-of-fee ROI > 0, game-clustered t >= 3.0, n >= 100. Cells overlap heavily across predictors, rules and thresholds, so the counts below are not independent tests and are not corrected for multiple testing.

| sport | cells (n>=100) | ROI > 0 | ROI > 0 and t >= 3 | rules clearing t >= 3 in both OOS seasons |
|---|---:|---:|---:|---:|
| NBA | 282 | 79 | 46 | 23 |
| NFL | 450 | 275 | 162 | 46 |
| NHL | 269 | 16 | 0 | 0 |
| NCAAB | 209 | 13 | 0 | n/a (one OOS season) |

- **NBA (proxy prices).** Market fair is a strong baseline (Brier 0.16016 in 2024-25, n=270,044, 439 games; 0.15998 in 2025-26, n=260,222, 435 games). hgb_s beats it in both OOS seasons: Brier diff -0.00033 (t=-3.62) and -0.00053 (t=-6.90). Buying every leg loses: ROI -2.61% (t=-17.18) and -2.46% (t=-16.78). The market-only YES floor 0.85 is flat: +0.08% (t=0.32) and +0.42% (t=1.63), fails. Model edge rules clear in both seasons: hgb_s EV>0.04 ROI +5.31% [3.60, 7.10] (n=10,584, t=6.17) and +6.58% [5.28, 7.91] (n=8,687, t=9.60); hgb_s EV>0.06 +9.09% [6.52, 11.77] (n=3,629, t=6.91) and +9.62% [7.33, 11.71] (n=2,973, t=8.86); logit EV>0.04 +4.27% (t=3.04) and +5.57% (t=4.48). Caveat: 631,421 of 779,307 NBA legs are priced at translated_main_fair (ask == fair) and 147,886 at consensus_main, so this is not confirmed executable Kalshi edge.
- **NFL (book_contract prices).** Buying every leg loses about -9.1% in both seasons. hgb_s beats fair on Brier in 2025-26 (diff -0.00415, t=-7.61) but not significantly in 2024-25 (diff -0.00307, t=-2.54). Edge rules clearing in both seasons: hgb_s EV>0.04 +11.71% [6.41, 16.63] (n=2,731, t=4.30) and +34.11% [26.34, 41.57] (n=725, t=8.65); Dec 16 p_logit_resid EV>0.04 +13.87% [8.26, 19.37] (n=3,538, t=4.86) and +17.38% [12.34, 22.44] (n=3,706, t=6.52). Right-tail floors on the Dec 16 tail models are very large: p_lgbm_tail floor 0.85 +43.91% [31.95, 54.94] (n=324, 75 games, t=7.09) and +69.84% [59.81, 77.25] (n=147, 40 games, t=15.74), with mean ask about 0.54-0.57 against hit 0.846 / 0.952. Treat these as needing a price-source and selection audit before any use; the 2025-26 subset is small.
- **NHL.** No cell clears t >= 3. New HGB models are worse than fair on Brier (hgb_s 2024-25 diff +0.00602, t=+4.20). hgb_s EV>0.04 ROI -8.98% (t=-2.63) and -0.91% (t=-0.23). logit 2025-26 Brier diff -0.00102 (t=-2.11), not significant at 3.
- **NCAAB (one OOS season, 2025-26, n=33,944, 5,748 games).** No cell clears t >= 3. No new model beats fair on Brier. Best edge cells: p_xgb_resid EV>0.04 +10.68% [1.19, 20.19] (n=306, t=2.18) and p_lgbm_resid +7.08% [0.82, 13.04] (n=642, t=2.27), both fail the bar. Buying every leg: -7.65%.
- **MLB (no prices, calibration only).** p1 beats p0 on Brier in all three OOS seasons: 2023 -0.0008 [-0.0011, -0.0005] (n=42,570), 2024 -0.0005 [-0.0008, -0.0003] (n=42,246), 2025 -0.0008 [-0.0012, -0.0004] (n=29,754). gid overlap 0.
- **NCAAF (secondary, 2026-11-24..2026-12-26 only, no prices).** p1 Brier 0.1484 vs p0 0.1499, diff -0.0015 [-0.0033, -0.0000] (n=11,938, 102 events). p1 >= 0.80: n=578, hit 0.8789 [0.8489, 0.9074] vs mean p 0.8650.
- **Forward 2026-27 (secondary).** NBA f_p_model Brier diff vs fair -0.0011 [-0.0020, -0.0003] (n=7,146). NCAAB f_p_model worse by +0.0129 [+0.0106, +0.0152] (n=51,051). NHL priced n=990, f_p_model diff +0.0009 [-0.0011, +0.0031].
- **Kalshi combos (recent window, secondary).** 527 settled tickets, 10 wins (1.90%), mean 31.24 legs. On 383 tickets with full side_ask, mean independence product 0.0368 and realized/independent 0.4971 (7 wins); model_p product 0.0572, realized/independent 0.2990. Realized combo wins came in below the independence product, which is consistent with positively correlated legs, but win counts are tiny. Leg side_ask: n=13,815, hit 0.8504 vs mean 0.8608, Brier 0.1196.
- **RFQ fill haircut.** 247 deduped rows: median filled/posted 0.6034, mean 0.5996, IQR 0.4290-0.8186, 49.4% below 0.60. By posted multiple, median ratio falls from 0.8867 (<50x, n=38) to 0.7060 (50-100x, n=37), 0.6442 (100-250x, n=49), 0.6474 (250-500x, n=35), 0.5330 (500-1000x, n=26), 0.3231 (>=1000x, n=62; 95.2% below 0.60). OLS slope of log fill ratio on log posted -0.2727, corr -0.7095. Target 1000x: n=39, median ratio 0.4310. Target 100x: n=29, median ratio 0.7162.
- **Dabble.** No fresh 16-leg v2.1 combinatorial resimulation was run. Graded 16-leg slip legs (CLA-089, Oct 21-Dec 25 2026): n=712, 258 games, hit 0.6320 vs mean market probability 0.6622; floor pm>=0.70 n=195 hit 0.6923 [0.6294, 0.7584] vs mean 0.7872; pm>=0.85 n=32 hit 0.8438 vs 0.9034. High-probability Dabble legs underperformed. ESS-003 2-3 leg slips show very large ROI at fixed 3x/6x (e.g. NBA D3_S2_sameplayer n=6,379, ROI +391.74% [383.31, 399.83]), but those multipliers are the fixed table, not observed adjusted multipliers, and ESS-003's own verdict was NO EDGE. Not executable evidence.

## 1. Batch telemetry

- Batch ID: c59b78af31ac4a4baa5fbd278974cc01
- Jobs: 39 submitted, 39 succeeded, 0 failed; sandboxes deleted: 39/39; cleanup_errors: []
- Shape: 39 parallel sandboxes x 2 vCPU / 4 GB (156 GB requested of 200 GB Tier 2)
- Wall clock: 1135.7 s (18.93 min), 8:28:32 PM -> 8:47:27 PM PT
- Estimated batch cost (runner ledger): 0.065412 USD; dry-run worst case was 0.151299 USD
- AFL-2 (bfcf968852f1) ran concurrently afterwards; the live account balance also reflects AFL-2 usage. AFL-2 sandboxes were not touched.

## 2. Datasets (safe research exports only; core 6 sports only)

| Extract (jobs/afl1_inputs/) | Source | Rows | Coverage |
|---|---|---:|---|
| fs_legs.parquet | research/freebuff_runs/fs_parlay_legs.parquet | 949,971 | NBA|2023-24 249,041, NBA|2024-25 270,044, NBA|2025-26 260,222, NCAAB|2024-25 34,342, NCAAB|2025-26 33,944, NFL|2023-24 25,258, NFL|2024-25 27,650, NFL|2025-26 29,168, NHL|2023-24 8,046, NHL|2024-25 6,070, NHL|2025-26 6,186 |
| fs_scored.parquet | research/freebuff_runs/fs_parlay_scored_nfl/nhl/ncaab.parquet (Dec 16 walk-forward model benchmark) | 170,664 | NCAAB|2024-25 34,342, NCAAB|2025-26 33,944, NFL|2023-24 25,258, NFL|2024-25 27,650, NFL|2025-26 29,168, NHL|2023-24 8,046, NHL|2024-25 6,070, NHL|2025-26 6,186 |
| fs_forward.parquet | research/freebuff_runs/fs_parlay_forward_legs.parquet | 59,814 | NBA|2026-27-Dec 7,280, NCAAB|2026-27-Dec 16,294, NCAAB|2026-27-Nov 34,757, NHL|2026-27-Dec 490, NHL|2026-27-Nov 993 (secondary) |
| mlb_wf_legs.parquet | research/claude_architect/reports/CLA-086_scripts/mlb_wf_legs.jsonl | 155,970 | 2022 41,400, 2023 42,570, 2024 42,246, 2025 29,754 |
| ncaaf_oof.parquet | research/claude_architect/reports/CLA-083_scripts/ncaaf_oof.jsonl | 11,938 | 2026-11-24..2026-12-26 (single season, secondary) |
| kalshi_combo_tickets/legs.parquet | data/real_kalshi_combos.jsonl (leg_grades rows, latest correction per ticker) | 555 tickets / 17,881 legs | legs by sport: NBA 9,957, NHL 3,666, NFL 2,370, NCAAB 1,322, NCAAF 557, MLB 9; dropped 1 ticket containing cwbb (non-core) legs |
| kalshi_mult_rows.parquet | data/real_kalshi_combos.jsonl (placement rows with posted/filled multipliers) | 368 rows / 355 keys | 1 ticket with a cwbb leg excluded |
| dabble_graded_legs.parquet | research/claude_architect/reports/CLA-089_scripts/dabble_nba/nhl_states.jsonl | 921 | 2026-10-21..2026-12-25 (secondary) |
| dabble_ess003_slips.parquet | research/freebuff_runs/ess003_dabble_slips.csv | 48,932 | 2024-10-04..2026-10-20; NBA 45,294, NHL 3,638 |

Protected files (master.db, pm.db, snapshots.db, WAL/SHM, :8787, production models) were not opened. No non-core sport rows were used (1 Kalshi combo ticket with women's college basketball legs and 1 multiplier row with a cwbb leg were excluded).

## 3. Design

- Walk-forward folds (expanding, earlier seasons only), verified zero gid overlap in every fold:

| sport | test_season | train_seasons | n_train | n_test | n_train_games | n_test_games | gid_overlap |
|---|---|---|---|---|---|---|---|
| NBA | 2024-25 | ['2023-24'] | 249041 | 270044 | 423 | 439 | 0 |
| NBA | 2025-26 | ['2023-24', '2024-25'] | 519085 | 260222 | 862 | 435 | 0 |
| NFL | 2024-25 | ['2023-24'] | 25258 | 27650 | 173 | 193 | 0 |
| NFL | 2025-26 | ['2023-24', '2024-25'] | 52908 | 29168 | 366 | 195 | 0 |
| NHL | 2024-25 | ['2023-24'] | 8046 | 6070 | 105 | 96 | 0 |
| NHL | 2025-26 | ['2023-24', '2024-25'] | 14116 | 6186 | 201 | 92 | 0 |
| NCAAB | 2025-26 | ['2024-25'] | 34342 | 33944 | 5763 | 5748 | 0 |

- Predictors per sport: market fair (no-vig), raw ask, Platt(fair), Platt(ask), isotonic(fair); logistic and HistGradientBoosting (hgb_s/m/l/reg) using market logit(fair)+logit(ask) plus sport features; plus _nomkt variants without market inputs. NFL/NHL/NCAAB also re-evaluated the Dec 16 scored benchmark models.
- Economics: buy at ask, Kalshi-style fee 0.07*ask*(1-ask) per contract; ROI net = sum(hit - ask - fee)/sum(ask + fee). Rules: probability floors 0.70-0.90 (also split YES/NO), and model edge EV = p - ask - fee > 0.02/0.04/0.06.
- Uncertainty: game-clustered bootstrap 95% CIs (1,000 draws) and game-clustered t-stats (CR0). Candidate bar used here: net ROI > 0 with clustered t >= 3.0 and n >= 100.
- Price caveat: NBA ask is a proxy for 631,421 of 779,307 legs (translated_main_fair, ask == fair) and consensus for 147,886; NFL/NHL/NCAAB asks are sportsbook contract prices, not Kalshi asks. Positive proxy-price ROI is not proof of executable Kalshi edge.

## 4. Calibration: OOS Brier vs market fair (negative diff = better than market)

| sport | test_season | predictor | n | n_games | brier | brier_fair | brier_diff_vs_fair | t_cluster_brier_diff |
|---|---|---|---|---|---|---|---|---|
| NBA | 2024-25 | ask | 270,044 | 439 | 0.16037 | 0.16016 | 0.00021 | 43.51 |
| NBA | 2024-25 | platt_fair | 270,044 | 439 | 0.16031 | 0.16016 | 0.00015 | 4.46 |
| NBA | 2024-25 | platt_ask | 270,044 | 439 | 0.16050 | 0.16016 | 0.00034 | 8.23 |
| NBA | 2024-25 | iso_fair | 270,044 | 439 | 0.16014 | 0.16016 | -0.00002 | -0.99 |
| NBA | 2025-26 | ask | 260,222 | 435 | 0.16019 | 0.15998 | 0.00021 | 40.25 |
| NBA | 2025-26 | platt_fair | 260,222 | 435 | 0.16009 | 0.15998 | 0.00011 | 4.40 |
| NBA | 2025-26 | platt_ask | 260,222 | 435 | 0.16028 | 0.15998 | 0.00030 | 9.35 |
| NBA | 2025-26 | iso_fair | 260,222 | 435 | 0.15994 | 0.15998 | -0.00004 | -2.33 |
| NBA | 2024-25 | logit | 270,044 | 439 | 0.15998 | 0.16016 | -0.00019 | -2.74 |
| NBA | 2025-26 | logit | 260,222 | 435 | 0.15983 | 0.15998 | -0.00015 | -2.45 |
| NBA | 2024-25 | logit_nomkt | 270,044 | 439 | 0.16558 | 0.16016 | 0.00542 | 35.62 |
| NBA | 2025-26 | logit_nomkt | 260,222 | 435 | 0.16538 | 0.15998 | 0.00540 | 34.34 |
| NBA | 2024-25 | hgb_s | 270,044 | 439 | 0.15983 | 0.16016 | -0.00033 | -3.62 |
| NBA | 2025-26 | hgb_s | 260,222 | 435 | 0.15945 | 0.15998 | -0.00053 | -6.90 |
| NBA | 2024-25 | hgb_m | 270,044 | 439 | 0.16030 | 0.16016 | 0.00014 | 1.01 |
| NBA | 2025-26 | hgb_m | 260,222 | 435 | 0.15971 | 0.15998 | -0.00027 | -2.45 |
| NBA | 2024-25 | hgb_l | 270,044 | 439 | 0.16070 | 0.16016 | 0.00054 | 3.46 |
| NBA | 2025-26 | hgb_l | 260,222 | 435 | 0.15997 | 0.15998 | -0.00001 | -0.05 |
| NBA | 2024-25 | hgb_reg | 270,044 | 439 | 0.15995 | 0.16016 | -0.00022 | -1.86 |
| NBA | 2025-26 | hgb_reg | 260,222 | 435 | 0.15952 | 0.15998 | -0.00046 | -5.08 |
| NBA | 2024-25 | hgb_m_nomkt | 270,044 | 439 | 0.16164 | 0.16016 | 0.00148 | 8.16 |
| NBA | 2025-26 | hgb_m_nomkt | 260,222 | 435 | 0.16082 | 0.15998 | 0.00084 | 5.05 |
| NFL | 2024-25 | ask | 27,650 | 193 | 0.24251 | 0.24133 | 0.00118 | 20.14 |
| NFL | 2024-25 | platt_fair | 27,650 | 193 | 0.24137 | 0.24133 | 0.00005 | 0.85 |
| NFL | 2024-25 | platt_ask | 27,650 | 193 | 0.24144 | 0.24133 | 0.00011 | 1.62 |
| NFL | 2024-25 | iso_fair | 27,650 | 193 | 0.24120 | 0.24133 | -0.00012 | -0.88 |
| NFL | 2025-26 | ask | 29,168 | 195 | 0.24875 | 0.24767 | 0.00108 | 46.42 |
| NFL | 2025-26 | platt_fair | 29,168 | 195 | 0.24770 | 0.24767 | 0.00003 | 1.74 |
| NFL | 2025-26 | platt_ask | 29,168 | 195 | 0.24773 | 0.24767 | 0.00006 | 2.34 |
| NFL | 2025-26 | iso_fair | 29,168 | 195 | 0.24767 | 0.24767 | -0.00000 | -0.01 |
| NFL | 2024-25 | logit | 27,650 | 193 | 0.24142 | 0.24133 | 0.00010 | 1.10 |
| NFL | 2025-26 | logit | 29,168 | 195 | 0.24767 | 0.24767 | 0.00000 | 0.09 |
| NFL | 2024-25 | logit_nomkt | 27,650 | 193 | 0.24968 | 0.24133 | 0.00835 | 10.85 |
| NFL | 2025-26 | logit_nomkt | 29,168 | 195 | 0.24943 | 0.24767 | 0.00176 | 4.09 |
| NFL | 2024-25 | hgb_s | 27,650 | 193 | 0.23825 | 0.24133 | -0.00307 | -2.54 |
| NFL | 2025-26 | hgb_s | 29,168 | 195 | 0.24352 | 0.24767 | -0.00415 | -7.61 |
| NFL | 2024-25 | hgb_m | 27,650 | 193 | 0.24128 | 0.24133 | -0.00005 | -0.04 |
| NFL | 2025-26 | hgb_m | 29,168 | 195 | 0.24122 | 0.24767 | -0.00645 | -5.82 |
| NFL | 2024-25 | hgb_l | 27,650 | 193 | 0.24492 | 0.24133 | 0.00359 | 2.50 |
| NFL | 2025-26 | hgb_l | 29,168 | 195 | 0.24436 | 0.24767 | -0.00331 | -4.61 |
| NFL | 2024-25 | hgb_reg | 27,650 | 193 | 0.24070 | 0.24133 | -0.00063 | -0.50 |
| NFL | 2025-26 | hgb_reg | 29,168 | 195 | 0.24267 | 0.24767 | -0.00500 | -6.30 |
| NFL | 2024-25 | hgb_m_nomkt | 27,650 | 193 | 0.25251 | 0.24133 | 0.01118 | 4.37 |
| NFL | 2025-26 | hgb_m_nomkt | 29,168 | 195 | 0.24866 | 0.24767 | 0.00098 | 0.50 |
| NHL | 2024-25 | ask | 6,070 | 96 | 0.24546 | 0.24420 | 0.00125 | 13.27 |
| NHL | 2024-25 | platt_fair | 6,070 | 96 | 0.24450 | 0.24420 | 0.00030 | 2.05 |
| NHL | 2024-25 | platt_ask | 6,070 | 96 | 0.24434 | 0.24420 | 0.00013 | 1.79 |
| NHL | 2024-25 | iso_fair | 6,070 | 96 | 0.24437 | 0.24420 | 0.00016 | 0.66 |
| NHL | 2025-26 | ask | 6,186 | 92 | 0.24203 | 0.24094 | 0.00109 | 11.33 |
| NHL | 2025-26 | platt_fair | 6,186 | 92 | 0.24092 | 0.24094 | -0.00002 | -0.29 |
| NHL | 2025-26 | platt_ask | 6,186 | 92 | 0.24093 | 0.24094 | -0.00000 | -0.15 |
| NHL | 2025-26 | iso_fair | 6,186 | 92 | 0.24122 | 0.24094 | 0.00028 | 0.96 |
| NHL | 2024-25 | logit | 6,070 | 96 | 0.24437 | 0.24420 | 0.00017 | 0.26 |
| NHL | 2025-26 | logit | 6,186 | 92 | 0.23991 | 0.24094 | -0.00102 | -2.11 |
| NHL | 2024-25 | logit_nomkt | 6,070 | 96 | 0.25198 | 0.24420 | 0.00778 | 3.33 |
| NHL | 2025-26 | logit_nomkt | 6,186 | 92 | 0.24789 | 0.24094 | 0.00695 | 3.83 |
| NHL | 2024-25 | hgb_s | 6,070 | 96 | 0.25022 | 0.24420 | 0.00602 | 4.20 |
| NHL | 2025-26 | hgb_s | 6,186 | 92 | 0.24381 | 0.24094 | 0.00287 | 2.37 |
| NHL | 2024-25 | hgb_m | 6,070 | 96 | 0.25953 | 0.24420 | 0.01532 | 6.83 |
| NHL | 2025-26 | hgb_m | 6,186 | 92 | 0.25027 | 0.24094 | 0.00933 | 4.83 |
| NHL | 2024-25 | hgb_l | 6,070 | 96 | 0.27007 | 0.24420 | 0.02587 | 9.07 |
| NHL | 2025-26 | hgb_l | 6,186 | 92 | 0.25391 | 0.24094 | 0.01297 | 6.12 |
| NHL | 2024-25 | hgb_reg | 6,070 | 96 | 0.25519 | 0.24420 | 0.01099 | 5.12 |
| NHL | 2025-26 | hgb_reg | 6,186 | 92 | 0.24774 | 0.24094 | 0.00680 | 4.11 |
| NHL | 2024-25 | hgb_m_nomkt | 6,070 | 96 | 0.26626 | 0.24420 | 0.02206 | 6.88 |
| NHL | 2025-26 | hgb_m_nomkt | 6,186 | 92 | 0.25430 | 0.24094 | 0.01337 | 5.22 |
| NCAAB | 2025-26 | ask | 33,944 | 5,748 | 0.22741 | 0.22674 | 0.00067 | 386.33 |
| NCAAB | 2025-26 | platt_fair | 33,944 | 5,748 | 0.22677 | 0.22674 | 0.00003 | 0.39 |
| NCAAB | 2025-26 | platt_ask | 33,944 | 5,748 | 0.22682 | 0.22674 | 0.00008 | 1.22 |
| NCAAB | 2025-26 | iso_fair | 33,944 | 5,748 | 0.22684 | 0.22674 | 0.00010 | 1.24 |
| NCAAB | 2025-26 | logit | 33,944 | 5,748 | 0.22678 | 0.22674 | 0.00004 | 0.50 |
| NCAAB | 2025-26 | logit_nomkt | 33,944 | 5,748 | 0.24588 | 0.22674 | 0.01913 | 26.02 |
| NCAAB | 2025-26 | hgb_s | 33,944 | 5,748 | 0.22709 | 0.22674 | 0.00035 | 1.19 |
| NCAAB | 2025-26 | hgb_m | 33,944 | 5,748 | 0.22849 | 0.22674 | 0.00174 | 4.00 |
| NCAAB | 2025-26 | hgb_l | 33,944 | 5,748 | 0.23061 | 0.22674 | 0.00387 | 7.13 |
| NCAAB | 2025-26 | hgb_reg | 33,944 | 5,748 | 0.22782 | 0.22674 | 0.00108 | 2.59 |
| NCAAB | 2025-26 | hgb_m_nomkt | 33,944 | 5,748 | 0.23700 | 0.22674 | 0.01026 | 11.58 |

Dec 16 scored benchmark models (Brier diff vs fair, game-clustered bootstrap 95% CI):

| sport | test_season | predictor | n | brier | logloss | ece10 | brier_diff_vs_ref | brier_diff_lo | brier_diff_hi |
|---|---|---|---|---|---|---|---|---|---|
| NFL | 2024-25 | fair | 27,650 | 0.2413 | 0.6752 | 0.0095 | 0.0000 | 0.0000 | 0.0000 |
| NFL | 2024-25 | ask | 27,650 | 0.2425 | 0.6778 | 0.0335 | 0.0012 | 0.0011 | 0.0013 |
| NFL | 2024-25 | p_prior | 27,650 | 0.2769 | 0.8109 | 0.1420 | 0.0356 | 0.0297 | 0.0415 |
| NFL | 2024-25 | p_param | 27,650 | 0.2678 | 0.7448 | 0.1098 | 0.0264 | 0.0215 | 0.0311 |
| NFL | 2024-25 | p_logit | 27,650 | 0.2412 | 0.6750 | 0.0094 | -0.0001 | -0.0031 | 0.0027 |
| NFL | 2024-25 | p_xgb_tail | 27,650 | 0.2428 | 0.6780 | 0.0428 | 0.0015 | -0.0019 | 0.0045 |
| NFL | 2024-25 | p_lgbm_tail | 27,650 | 0.2458 | 0.6849 | 0.0560 | 0.0045 | 0.0004 | 0.0084 |
| NFL | 2024-25 | p_mono_xgb_tail | 27,650 | 0.2415 | 0.6754 | 0.0360 | 0.0001 | -0.0030 | 0.0030 |
| NFL | 2024-25 | p_mono_lgbm_tail | 27,650 | 0.2438 | 0.6807 | 0.0550 | 0.0025 | -0.0013 | 0.0060 |
| NFL | 2024-25 | p_xgb_count | 27,650 | 0.2582 | 0.7229 | 0.0937 | 0.0169 | 0.0116 | 0.0220 |
| NFL | 2024-25 | p_lgbm_count | 27,650 | 0.2595 | 0.7269 | 0.0993 | 0.0182 | 0.0129 | 0.0236 |
| NFL | 2024-25 | p_mono_xgb_count | 27,650 | 0.2581 | 0.7208 | 0.0959 | 0.0167 | 0.0117 | 0.0218 |
| NFL | 2024-25 | p_mono_lgbm_count | 27,650 | 0.2577 | 0.7195 | 0.0944 | 0.0164 | 0.0110 | 0.0217 |
| NFL | 2024-25 | p_logit_resid | 27,650 | 0.2362 | 0.6645 | 0.0094 | -0.0052 | -0.0077 | -0.0027 |
| NFL | 2024-25 | p_xgb_resid | 27,650 | 0.2406 | 0.6735 | 0.0368 | -0.0007 | -0.0039 | 0.0021 |
| NFL | 2024-25 | p_lgbm_resid | 27,650 | 0.2443 | 0.6823 | 0.0563 | 0.0030 | -0.0008 | 0.0068 |
| NFL | 2025-26 | fair | 29,168 | 0.2477 | 0.6884 | 0.0099 | 0.0000 | 0.0000 | 0.0000 |
| NFL | 2025-26 | ask | 29,168 | 0.2488 | 0.6906 | 0.0332 | 0.0011 | 0.0010 | 0.0011 |
| NFL | 2025-26 | p_prior | 29,168 | 0.2861 | 0.8384 | 0.1531 | 0.0385 | 0.0324 | 0.0446 |
| NFL | 2025-26 | p_param | 29,168 | 0.2698 | 0.7465 | 0.1104 | 0.0222 | 0.0171 | 0.0270 |
| NFL | 2025-26 | p_logit | 29,168 | 0.2433 | 0.6794 | 0.0150 | -0.0044 | -0.0069 | -0.0017 |
| NFL | 2025-26 | p_xgb_tail | 29,168 | 0.2414 | 0.6749 | 0.0184 | -0.0063 | -0.0092 | -0.0033 |
| NFL | 2025-26 | p_lgbm_tail | 29,168 | 0.2425 | 0.6771 | 0.0261 | -0.0052 | -0.0083 | -0.0020 |
| NFL | 2025-26 | p_mono_xgb_tail | 29,168 | 0.2423 | 0.6770 | 0.0162 | -0.0053 | -0.0082 | -0.0023 |
| NFL | 2025-26 | p_mono_lgbm_tail | 29,168 | 0.2429 | 0.6780 | 0.0210 | -0.0048 | -0.0081 | -0.0013 |
| NFL | 2025-26 | p_xgb_count | 29,168 | 0.2564 | 0.7124 | 0.0875 | 0.0088 | 0.0034 | 0.0142 |
| NFL | 2025-26 | p_lgbm_count | 29,168 | 0.2602 | 0.7257 | 0.0932 | 0.0125 | 0.0068 | 0.0185 |
| NFL | 2025-26 | p_mono_xgb_count | 29,168 | 0.2576 | 0.7154 | 0.0850 | 0.0099 | 0.0043 | 0.0157 |
| NFL | 2025-26 | p_mono_lgbm_count | 29,168 | 0.2591 | 0.7214 | 0.0892 | 0.0114 | 0.0056 | 0.0174 |
| NFL | 2025-26 | p_logit_resid | 29,168 | 0.2414 | 0.6754 | 0.0124 | -0.0063 | -0.0088 | -0.0037 |
| NFL | 2025-26 | p_xgb_resid | 29,168 | 0.2402 | 0.6723 | 0.0109 | -0.0074 | -0.0100 | -0.0047 |
| NFL | 2025-26 | p_lgbm_resid | 29,168 | 0.2422 | 0.6765 | 0.0255 | -0.0055 | -0.0087 | -0.0024 |
| NHL | 2024-25 | fair | 6,070 | 0.2442 | 0.6814 | 0.0149 | 0.0000 | 0.0000 | 0.0000 |
| NHL | 2024-25 | ask | 6,070 | 0.2455 | 0.6840 | 0.0333 | 0.0013 | 0.0011 | 0.0014 |
| NHL | 2024-25 | p_prior | 6,070 | 0.2522 | 0.7005 | 0.0545 | 0.0080 | 0.0034 | 0.0122 |
| NHL | 2024-25 | p_param | 6,070 | 0.2508 | 0.6969 | 0.0546 | 0.0066 | 0.0024 | 0.0103 |
| NHL | 2024-25 | p_logit | 6,070 | 0.2498 | 0.6935 | 0.0486 | 0.0056 | 0.0018 | 0.0091 |
| NHL | 2024-25 | p_xgb_tail | 6,070 | 0.2505 | 0.6946 | 0.0461 | 0.0063 | 0.0021 | 0.0109 |
| NHL | 2024-25 | p_lgbm_tail | 6,070 | 0.2568 | 0.7089 | 0.0706 | 0.0126 | 0.0073 | 0.0185 |
| NHL | 2024-25 | p_mono_xgb_tail | 6,070 | 0.2506 | 0.6950 | 0.0389 | 0.0064 | 0.0027 | 0.0105 |
| NHL | 2024-25 | p_mono_lgbm_tail | 6,070 | 0.2560 | 0.7068 | 0.0767 | 0.0118 | 0.0070 | 0.0174 |
| NHL | 2024-25 | p_xgb_count | 6,070 | 0.2520 | 0.6990 | 0.0656 | 0.0078 | 0.0034 | 0.0116 |
| NHL | 2024-25 | p_lgbm_count | 6,070 | 0.2521 | 0.6991 | 0.0616 | 0.0079 | 0.0035 | 0.0119 |
| NHL | 2024-25 | p_mono_xgb_count | 6,070 | 0.2517 | 0.6984 | 0.0610 | 0.0075 | 0.0029 | 0.0117 |
| NHL | 2024-25 | p_mono_lgbm_count | 6,070 | 0.2511 | 0.6968 | 0.0603 | 0.0069 | 0.0028 | 0.0108 |
| NHL | 2024-25 | p_logit_resid | 6,070 | 0.2461 | 0.6856 | 0.0371 | 0.0019 | -0.0006 | 0.0043 |
| NHL | 2024-25 | p_xgb_resid | 6,070 | 0.2491 | 0.6921 | 0.0454 | 0.0049 | 0.0019 | 0.0084 |
| NHL | 2024-25 | p_lgbm_resid | 6,070 | 0.2576 | 0.7107 | 0.0821 | 0.0134 | 0.0091 | 0.0180 |
| NHL | 2025-26 | fair | 6,186 | 0.2409 | 0.6747 | 0.0240 | 0.0000 | 0.0000 | 0.0000 |
| NHL | 2025-26 | ask | 6,186 | 0.2420 | 0.6769 | 0.0334 | 0.0011 | 0.0009 | 0.0013 |
| NHL | 2025-26 | p_prior | 6,186 | 0.2460 | 0.6863 | 0.0397 | 0.0051 | 0.0012 | 0.0093 |
| NHL | 2025-26 | p_param | 6,186 | 0.2462 | 0.6862 | 0.0390 | 0.0053 | 0.0017 | 0.0089 |
| NHL | 2025-26 | p_logit | 6,186 | 0.2455 | 0.6843 | 0.0145 | 0.0045 | 0.0015 | 0.0074 |
| NHL | 2025-26 | p_xgb_tail | 6,186 | 0.2482 | 0.6897 | 0.0370 | 0.0073 | 0.0039 | 0.0109 |
| NHL | 2025-26 | p_lgbm_tail | 6,186 | 0.2502 | 0.6942 | 0.0442 | 0.0093 | 0.0049 | 0.0138 |
| NHL | 2025-26 | p_mono_xgb_tail | 6,186 | 0.2465 | 0.6860 | 0.0229 | 0.0055 | 0.0023 | 0.0089 |
| NHL | 2025-26 | p_mono_lgbm_tail | 6,186 | 0.2483 | 0.6901 | 0.0459 | 0.0073 | 0.0028 | 0.0120 |
| NHL | 2025-26 | p_xgb_count | 6,186 | 0.2476 | 0.6896 | 0.0339 | 0.0067 | 0.0025 | 0.0109 |
| NHL | 2025-26 | p_lgbm_count | 6,186 | 0.2479 | 0.6904 | 0.0437 | 0.0070 | 0.0029 | 0.0107 |
| NHL | 2025-26 | p_mono_xgb_count | 6,186 | 0.2475 | 0.6891 | 0.0352 | 0.0065 | 0.0025 | 0.0105 |
| NHL | 2025-26 | p_mono_lgbm_count | 6,186 | 0.2475 | 0.6890 | 0.0425 | 0.0066 | 0.0026 | 0.0105 |
| NHL | 2025-26 | p_logit_resid | 6,186 | 0.2422 | 0.6773 | 0.0133 | 0.0012 | -0.0008 | 0.0033 |
| NHL | 2025-26 | p_xgb_resid | 6,186 | 0.2452 | 0.6837 | 0.0295 | 0.0042 | 0.0011 | 0.0074 |
| NHL | 2025-26 | p_lgbm_resid | 6,186 | 0.2483 | 0.6907 | 0.0424 | 0.0073 | 0.0034 | 0.0115 |
| NCAAB | 2025-26 | fair | 33,944 | 0.2267 | 0.6396 | 0.0059 | 0.0000 | 0.0000 | 0.0000 |
| NCAAB | 2025-26 | ask | 33,944 | 0.2274 | 0.6413 | 0.0254 | 0.0007 | 0.0007 | 0.0007 |
| NCAAB | 2025-26 | p_prior | 33,944 | 0.2413 | 0.6744 | 0.0805 | 0.0146 | 0.0127 | 0.0164 |
| NCAAB | 2025-26 | p_param | 33,944 | 0.2413 | 0.6744 | 0.0805 | 0.0146 | 0.0127 | 0.0164 |
| NCAAB | 2025-26 | p_logit | 33,944 | 0.2459 | 0.6849 | 0.0072 | 0.0191 | 0.0177 | 0.0205 |
| NCAAB | 2025-26 | p_xgb_tail | 33,944 | 0.2344 | 0.6607 | 0.0147 | 0.0077 | 0.0065 | 0.0089 |
| NCAAB | 2025-26 | p_lgbm_tail | 33,944 | 0.2342 | 0.6603 | 0.0118 | 0.0075 | 0.0064 | 0.0086 |
| NCAAB | 2025-26 | p_mono_xgb_tail | 33,944 | 0.2344 | 0.6607 | 0.0147 | 0.0077 | 0.0065 | 0.0089 |
| NCAAB | 2025-26 | p_mono_lgbm_tail | 33,944 | 0.2342 | 0.6603 | 0.0118 | 0.0075 | 0.0064 | 0.0086 |
| NCAAB | 2025-26 | p_logit_resid | 33,944 | 0.2268 | 0.6394 | 0.0092 | 0.0000 | -0.0001 | 0.0002 |
| NCAAB | 2025-26 | p_xgb_resid | 33,944 | 0.2264 | 0.6392 | 0.0124 | -0.0003 | -0.0007 | 0.0001 |
| NCAAB | 2025-26 | p_lgbm_resid | 33,944 | 0.2266 | 0.6397 | 0.0082 | -0.0001 | -0.0006 | 0.0003 |
| NCAAB | 2025-26 | p_provided_model | 33,944 | 0.2413 | 0.6744 | 0.0805 | 0.0146 | 0.0127 | 0.0164 |

## 5. Strategy rules: net ROI with game-clustered t

Cells = predictor x rule x test season with n >= 100. pos = net ROI > 0; t3 = net ROI > 0 and clustered t >= 3.0.

| sport | cells | pos | t3 |
|---|---|---|---|
| NBA | 282 | 79 | 46 |
| NCAAB | 209 | 13 | 0 |
| NFL | 450 | 275 | 162 |
| NHL | 269 | 16 | 0 |

### 5a. Edge rules (EV > 0.04 after fee), all model predictors

| sport | test_season | predictor | rule | n | n_games | hit | mean_p | mean_ask | roi_net_pct | roi_net_lo_pct | roi_net_hi_pct | t_cluster_pnl | clears_t3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 2024-25 | hgb_l | edge_ev_gt_0.04 | 24,696 | 439 | 0.7734 | 0.8218 | 0.7406 | 2.68 | 1.51 | 3.85 | 4.51 | True |
| NBA | 2025-26 | hgb_l | edge_ev_gt_0.04 | 19,664 | 435 | 0.8031 | 0.8320 | 0.7553 | 4.65 | 3.45 | 5.72 | 7.80 | True |
| NBA | 2024-25 | hgb_m | edge_ev_gt_0.04 | 20,038 | 439 | 0.7765 | 0.8139 | 0.7359 | 3.73 | 2.27 | 5.08 | 5.52 | True |
| NBA | 2025-26 | hgb_m | edge_ev_gt_0.04 | 16,282 | 435 | 0.8166 | 0.8360 | 0.7618 | 5.54 | 4.34 | 6.68 | 9.38 | True |
| NBA | 2024-25 | hgb_m_nomkt | edge_ev_gt_0.04 | 32,595 | 439 | 0.7160 | 0.7742 | 0.6903 | 1.72 | 0.68 | 2.79 | 3.23 | True |
| NBA | 2025-26 | hgb_m_nomkt | edge_ev_gt_0.04 | 28,152 | 435 | 0.7312 | 0.7814 | 0.7011 | 2.35 | 1.31 | 3.48 | 4.10 | True |
| NBA | 2024-25 | hgb_reg | edge_ev_gt_0.04 | 16,376 | 439 | 0.7937 | 0.8143 | 0.7396 | 5.51 | 4.12 | 6.80 | 7.69 | True |
| NBA | 2025-26 | hgb_reg | edge_ev_gt_0.04 | 13,740 | 435 | 0.8292 | 0.8457 | 0.7741 | 5.54 | 4.31 | 6.88 | 8.97 | True |
| NBA | 2024-25 | hgb_s | edge_ev_gt_0.04 | 10,584 | 439 | 0.7974 | 0.8152 | 0.7450 | 5.31 | 3.60 | 7.10 | 6.17 | True |
| NBA | 2025-26 | hgb_s | edge_ev_gt_0.04 | 8,687 | 430 | 0.8523 | 0.8577 | 0.7887 | 6.58 | 5.28 | 7.91 | 9.60 | True |
| NBA | 2024-25 | logit | edge_ev_gt_0.04 | 6,145 | 384 | 0.6955 | 0.7246 | 0.6517 | 4.27 | 1.53 | 6.90 | 3.04 | True |
| NBA | 2025-26 | logit | edge_ev_gt_0.04 | 6,515 | 378 | 0.7144 | 0.7374 | 0.6615 | 5.57 | 3.10 | 7.90 | 4.48 | True |
| NBA | 2024-25 | logit_nomkt | edge_ev_gt_0.04 | 55,329 | 439 | 0.6513 | 0.7553 | 0.6498 | -1.93 | -2.67 | -1.21 | -5.14 | False |
| NBA | 2025-26 | logit_nomkt | edge_ev_gt_0.04 | 55,221 | 435 | 0.6567 | 0.7600 | 0.6550 | -1.87 | -2.58 | -1.13 | -5.09 | False |
| NCAAB | 2025-26 | hgb_l | edge_ev_gt_0.04 | 4,820 | 3,516 | 0.5834 | 0.6890 | 0.5861 | -2.96 | -5.13 | -0.50 | -2.64 | False |
| NCAAB | 2025-26 | hgb_m | edge_ev_gt_0.04 | 3,553 | 2,870 | 0.6186 | 0.6979 | 0.6032 | 0.13 | -2.28 | 2.48 | 0.10 | False |
| NCAAB | 2025-26 | hgb_m_nomkt | edge_ev_gt_0.04 | 7,780 | 4,777 | 0.4661 | 0.5982 | 0.4648 | -2.96 | -5.09 | -0.78 | -2.66 | False |
| NCAAB | 2025-26 | hgb_reg | edge_ev_gt_0.04 | 3,043 | 2,498 | 0.5912 | 0.6594 | 0.5684 | 1.18 | -1.69 | 4.02 | 0.81 | False |
| NCAAB | 2025-26 | hgb_s | edge_ev_gt_0.04 | 1,509 | 1,397 | 0.6329 | 0.6726 | 0.5965 | 3.51 | -0.25 | 7.33 | 1.83 | False |
| NCAAB | 2025-26 | logit_nomkt | edge_ev_gt_0.04 | 6,356 | 4,608 | 0.3250 | 0.4959 | 0.3570 | -12.48 | -15.48 | -9.39 | -8.54 | False |
| NCAAB | 2025-26 | p_lgbm_resid | edge_ev_gt_0.04 | 642 | 628 | 0.6262 | 0.6417 | 0.5692 | 7.08 | 0.82 | 13.04 | 2.27 | False |
| NCAAB | 2025-26 | p_lgbm_tail | edge_ev_gt_0.04 | 4,462 | 3,878 | 0.3933 | 0.5322 | 0.4002 | -5.03 | -8.02 | -2.05 | -3.24 | False |
| NCAAB | 2025-26 | p_logit | edge_ev_gt_0.04 | 6,356 | 4,608 | 0.3250 | 0.4959 | 0.3570 | -12.48 | -15.48 | -9.39 | -8.54 | False |
| NCAAB | 2025-26 | p_mono_lgbm_tail | edge_ev_gt_0.04 | 4,462 | 3,878 | 0.3933 | 0.5322 | 0.4002 | -5.03 | -8.02 | -2.05 | -3.24 | False |
| NCAAB | 2025-26 | p_mono_xgb_tail | edge_ev_gt_0.04 | 4,368 | 3,859 | 0.3821 | 0.5320 | 0.3993 | -7.51 | -10.64 | -4.56 | -4.77 | False |
| NCAAB | 2025-26 | p_param | edge_ev_gt_0.04 | 7,950 | 4,389 | 0.4989 | 0.6546 | 0.5310 | -8.87 | -11.21 | -6.58 | -7.66 | False |
| NCAAB | 2025-26 | p_prior | edge_ev_gt_0.04 | 7,950 | 4,389 | 0.4989 | 0.6546 | 0.5310 | -8.87 | -11.21 | -6.58 | -7.66 | False |
| NCAAB | 2025-26 | p_provided_model | edge_ev_gt_0.04 | 7,950 | 4,389 | 0.4989 | 0.6546 | 0.5310 | -8.87 | -11.21 | -6.58 | -7.66 | False |
| NCAAB | 2025-26 | p_xgb_resid | edge_ev_gt_0.04 | 306 | 306 | 0.6046 | 0.5970 | 0.5297 | 10.68 | 1.19 | 20.19 | 2.18 | False |
| NCAAB | 2025-26 | p_xgb_tail | edge_ev_gt_0.04 | 4,368 | 3,859 | 0.3821 | 0.5320 | 0.3993 | -7.51 | -10.64 | -4.56 | -4.77 | False |
| NFL | 2024-25 | hgb_l | edge_ev_gt_0.04 | 5,051 | 193 | 0.5656 | 0.6764 | 0.5344 | 2.70 | -0.49 | 6.07 | 1.61 | False |
| NFL | 2025-26 | hgb_l | edge_ev_gt_0.04 | 2,005 | 194 | 0.6244 | 0.6387 | 0.5393 | 12.24 | 6.50 | 17.72 | 4.59 | True |
| NFL | 2024-25 | hgb_m | edge_ev_gt_0.04 | 3,960 | 193 | 0.5616 | 0.6499 | 0.5167 | 5.36 | 1.25 | 9.17 | 2.62 | False |
| NFL | 2025-26 | hgb_m | edge_ev_gt_0.04 | 2,725 | 194 | 0.6745 | 0.6628 | 0.5357 | 22.00 | 16.91 | 26.79 | 8.76 | True |
| NFL | 2024-25 | hgb_m_nomkt | edge_ev_gt_0.04 | 7,797 | 193 | 0.5278 | 0.6709 | 0.5082 | 0.50 | -3.17 | 4.53 | 0.27 | False |
| NFL | 2025-26 | hgb_m_nomkt | edge_ev_gt_0.04 | 6,537 | 195 | 0.5767 | 0.6717 | 0.5238 | 6.59 | 2.60 | 10.54 | 3.24 | True |
| NFL | 2024-25 | hgb_reg | edge_ev_gt_0.04 | 3,813 | 192 | 0.5476 | 0.6220 | 0.4993 | 6.15 | 1.98 | 10.29 | 2.81 | False |
| NFL | 2025-26 | hgb_reg | edge_ev_gt_0.04 | 2,012 | 194 | 0.6690 | 0.6329 | 0.5329 | 21.63 | 16.06 | 27.23 | 7.58 | True |
| NFL | 2024-25 | hgb_s | edge_ev_gt_0.04 | 2,731 | 190 | 0.5617 | 0.6206 | 0.4865 | 11.71 | 6.41 | 16.63 | 4.30 | True |
| NFL | 2025-26 | hgb_s | edge_ev_gt_0.04 | 725 | 166 | 0.7462 | 0.6261 | 0.5394 | 34.11 | 26.34 | 41.57 | 8.65 | True |
| NFL | 2024-25 | logit_nomkt | edge_ev_gt_0.04 | 2,978 | 192 | 0.3146 | 0.4968 | 0.3383 | -11.04 | -15.85 | -6.64 | -4.56 | False |
| NFL | 2025-26 | logit_nomkt | edge_ev_gt_0.04 | 1,124 | 191 | 0.3754 | 0.5011 | 0.4070 | -11.40 | -18.22 | -4.71 | -3.48 | False |
| NFL | 2024-25 | p_lgbm_count | edge_ev_gt_0.04 | 8,419 | 193 | 0.5345 | 0.6974 | 0.5291 | -2.09 | -5.61 | 1.39 | -1.19 | False |
| NFL | 2025-26 | p_lgbm_count | edge_ev_gt_0.04 | 9,141 | 195 | 0.5624 | 0.7060 | 0.5303 | 2.72 | -1.02 | 6.07 | 1.48 | False |
| NFL | 2024-25 | p_lgbm_resid | edge_ev_gt_0.04 | 6,354 | 193 | 0.5472 | 0.6614 | 0.5226 | 1.41 | -2.66 | 5.16 | 0.73 | False |
| NFL | 2025-26 | p_lgbm_resid | edge_ev_gt_0.04 | 4,746 | 194 | 0.6085 | 0.6649 | 0.5325 | 10.68 | 5.92 | 15.16 | 4.73 | True |
| NFL | 2024-25 | p_lgbm_tail | edge_ev_gt_0.04 | 6,543 | 193 | 0.5207 | 0.6419 | 0.5011 | 0.52 | -3.51 | 4.56 | 0.25 | False |
| NFL | 2025-26 | p_lgbm_tail | edge_ev_gt_0.04 | 5,137 | 195 | 0.5898 | 0.6523 | 0.5206 | 9.66 | 5.66 | 14.01 | 4.55 | True |
| NFL | 2024-25 | p_logit | edge_ev_gt_0.04 | 4,913 | 193 | 0.5109 | 0.5836 | 0.4578 | 7.69 | 3.23 | 11.95 | 3.42 | True |
| NFL | 2025-26 | p_logit | edge_ev_gt_0.04 | 4,341 | 195 | 0.5881 | 0.6122 | 0.5058 | 12.42 | 7.96 | 16.82 | 5.40 | True |
| NFL | 2024-25 | p_logit_resid | edge_ev_gt_0.04 | 3,538 | 191 | 0.5978 | 0.6074 | 0.5080 | 13.87 | 8.26 | 19.37 | 4.86 | True |
| NFL | 2025-26 | p_logit_resid | edge_ev_gt_0.04 | 3,706 | 194 | 0.6427 | 0.6283 | 0.5303 | 17.38 | 12.34 | 22.44 | 6.52 | True |
| NFL | 2024-25 | p_mono_lgbm_count | edge_ev_gt_0.04 | 8,135 | 193 | 0.5356 | 0.6919 | 0.5271 | -1.53 | -4.99 | 2.20 | -0.86 | False |
| NFL | 2025-26 | p_mono_lgbm_count | edge_ev_gt_0.04 | 8,833 | 195 | 0.5593 | 0.6986 | 0.5303 | 2.14 | -1.54 | 5.70 | 1.12 | False |
| NFL | 2024-25 | p_mono_lgbm_tail | edge_ev_gt_0.04 | 6,189 | 193 | 0.5356 | 0.6436 | 0.5048 | 2.66 | -1.25 | 6.31 | 1.38 | False |
| NFL | 2025-26 | p_mono_lgbm_tail | edge_ev_gt_0.04 | 4,906 | 195 | 0.5826 | 0.6555 | 0.5222 | 7.99 | 3.50 | 12.36 | 3.45 | True |
| NFL | 2024-25 | p_mono_xgb_count | edge_ev_gt_0.04 | 8,056 | 193 | 0.5335 | 0.6923 | 0.5277 | -2.01 | -5.47 | 1.67 | -1.13 | False |
| NFL | 2025-26 | p_mono_xgb_count | edge_ev_gt_0.04 | 8,490 | 195 | 0.5571 | 0.6920 | 0.5297 | 1.85 | -1.82 | 5.50 | 0.96 | False |
| NFL | 2024-25 | p_mono_xgb_tail | edge_ev_gt_0.04 | 4,984 | 193 | 0.5319 | 0.6181 | 0.4901 | 4.94 | 0.97 | 9.25 | 2.37 | False |
| NFL | 2025-26 | p_mono_xgb_tail | edge_ev_gt_0.04 | 3,885 | 194 | 0.6095 | 0.6521 | 0.5178 | 13.91 | 9.14 | 18.88 | 5.62 | True |
| NFL | 2024-25 | p_param | edge_ev_gt_0.04 | 7,628 | 193 | 0.4607 | 0.6585 | 0.5124 | -12.97 | -16.61 | -9.16 | -6.96 | False |
| NFL | 2025-26 | p_param | edge_ev_gt_0.04 | 7,947 | 195 | 0.4919 | 0.6742 | 0.5285 | -9.87 | -13.70 | -5.64 | -4.93 | False |
| NFL | 2024-25 | p_prior | edge_ev_gt_0.04 | 8,548 | 193 | 0.4745 | 0.7004 | 0.5264 | -12.65 | -16.28 | -9.09 | -7.07 | False |
| NFL | 2025-26 | p_prior | edge_ev_gt_0.04 | 9,360 | 195 | 0.4892 | 0.7123 | 0.5330 | -11.10 | -14.64 | -7.49 | -5.92 | False |
| NFL | 2024-25 | p_xgb_count | edge_ev_gt_0.04 | 8,156 | 193 | 0.5367 | 0.6951 | 0.5285 | -1.60 | -4.95 | 1.74 | -0.92 | False |
| NFL | 2025-26 | p_xgb_count | edge_ev_gt_0.04 | 8,654 | 195 | 0.5622 | 0.6942 | 0.5297 | 2.78 | -0.93 | 6.14 | 1.53 | False |
| NFL | 2024-25 | p_xgb_resid | edge_ev_gt_0.04 | 4,816 | 193 | 0.5490 | 0.6400 | 0.5181 | 2.62 | -1.72 | 6.98 | 1.14 | False |
| NFL | 2025-26 | p_xgb_resid | edge_ev_gt_0.04 | 3,288 | 194 | 0.6420 | 0.6678 | 0.5319 | 16.91 | 11.70 | 21.88 | 6.30 | True |
| NFL | 2024-25 | p_xgb_tail | edge_ev_gt_0.04 | 5,377 | 193 | 0.5179 | 0.6196 | 0.4880 | 2.60 | -1.90 | 6.96 | 1.21 | False |
| NFL | 2025-26 | p_xgb_tail | edge_ev_gt_0.04 | 3,990 | 195 | 0.6170 | 0.6497 | 0.5160 | 15.71 | 11.03 | 20.47 | 6.36 | True |
| NHL | 2024-25 | hgb_l | edge_ev_gt_0.04 | 1,867 | 96 | 0.5281 | 0.7081 | 0.5501 | -6.81 | -10.76 | -3.39 | -3.60 | False |
| NHL | 2025-26 | hgb_l | edge_ev_gt_0.04 | 1,449 | 92 | 0.5162 | 0.6664 | 0.5349 | -6.39 | -10.69 | -1.80 | -2.77 | False |
| NHL | 2024-25 | hgb_m | edge_ev_gt_0.04 | 1,474 | 96 | 0.5129 | 0.6753 | 0.5415 | -8.10 | -12.34 | -3.41 | -3.67 | False |
| NHL | 2025-26 | hgb_m | edge_ev_gt_0.04 | 1,147 | 92 | 0.5057 | 0.6453 | 0.5245 | -6.54 | -12.70 | -0.76 | -2.19 | False |
| NHL | 2024-25 | hgb_m_nomkt | edge_ev_gt_0.04 | 1,749 | 96 | 0.4917 | 0.6646 | 0.5142 | -7.42 | -12.46 | -2.61 | -2.92 | False |
| NHL | 2025-26 | hgb_m_nomkt | edge_ev_gt_0.04 | 1,517 | 92 | 0.4799 | 0.6318 | 0.4970 | -6.61 | -11.39 | -1.97 | -2.59 | False |
| NHL | 2024-25 | hgb_reg | edge_ev_gt_0.04 | 1,287 | 96 | 0.5051 | 0.6516 | 0.5365 | -8.71 | -14.28 | -3.25 | -3.11 | False |
| NHL | 2025-26 | hgb_reg | edge_ev_gt_0.04 | 996 | 92 | 0.4859 | 0.6167 | 0.5129 | -8.25 | -13.95 | -2.22 | -2.77 | False |
| NHL | 2024-25 | hgb_s | edge_ev_gt_0.04 | 675 | 96 | 0.4874 | 0.6233 | 0.5191 | -8.98 | -15.85 | -2.32 | -2.63 | False |
| NHL | 2025-26 | hgb_s | edge_ev_gt_0.04 | 494 | 91 | 0.5223 | 0.6053 | 0.5106 | -0.91 | -8.65 | 6.86 | -0.23 | False |
| NHL | 2024-25 | logit_nomkt | edge_ev_gt_0.04 | 1,417 | 96 | 0.4439 | 0.5622 | 0.4426 | -3.44 | -9.77 | 2.94 | -1.06 | False |
| NHL | 2025-26 | logit_nomkt | edge_ev_gt_0.04 | 1,305 | 92 | 0.4107 | 0.5317 | 0.4209 | -6.20 | -12.72 | 0.56 | -1.82 | False |
| NHL | 2024-25 | p_lgbm_count | edge_ev_gt_0.04 | 1,232 | 96 | 0.5041 | 0.6325 | 0.5179 | -5.74 | -11.66 | -0.41 | -1.99 | False |
| NHL | 2025-26 | p_lgbm_count | edge_ev_gt_0.04 | 1,134 | 92 | 0.5035 | 0.6211 | 0.5087 | -4.18 | -10.19 | 1.59 | -1.32 | False |
| NHL | 2024-25 | p_lgbm_resid | edge_ev_gt_0.04 | 1,310 | 96 | 0.4885 | 0.6539 | 0.5390 | -12.09 | -17.77 | -6.09 | -4.17 | False |
| NHL | 2025-26 | p_lgbm_resid | edge_ev_gt_0.04 | 1,071 | 92 | 0.4911 | 0.6228 | 0.5170 | -8.00 | -14.66 | -1.09 | -2.34 | False |
| NHL | 2024-25 | p_lgbm_tail | edge_ev_gt_0.04 | 1,489 | 96 | 0.4815 | 0.6264 | 0.4973 | -6.36 | -12.79 | -0.21 | -2.06 | False |
| NHL | 2025-26 | p_lgbm_tail | edge_ev_gt_0.04 | 1,227 | 92 | 0.4629 | 0.5974 | 0.4815 | -7.13 | -14.10 | 0.09 | -1.99 | False |
| NHL | 2024-25 | p_logit | edge_ev_gt_0.04 | 990 | 96 | 0.4879 | 0.6036 | 0.4981 | -5.26 | -11.76 | 1.43 | -1.53 | False |
| NHL | 2025-26 | p_logit | edge_ev_gt_0.04 | 760 | 92 | 0.4513 | 0.5662 | 0.4703 | -7.38 | -14.28 | -0.11 | -2.02 | False |
| NHL | 2024-25 | p_logit_resid | edge_ev_gt_0.04 | 327 | 55 | 0.5443 | 0.6164 | 0.5324 | -0.91 | -12.64 | 11.04 | -0.15 | False |
| NHL | 2025-26 | p_logit_resid | edge_ev_gt_0.04 | 155 | 29 | 0.4452 | 0.5881 | 0.5104 | -15.59 | -31.91 | 4.63 | -1.57 | False |
| NHL | 2024-25 | p_mono_lgbm_count | edge_ev_gt_0.04 | 1,085 | 96 | 0.5198 | 0.6307 | 0.5206 | -3.29 | -8.80 | 2.91 | -1.04 | False |
| NHL | 2025-26 | p_mono_lgbm_count | edge_ev_gt_0.04 | 999 | 92 | 0.4995 | 0.6183 | 0.5110 | -5.38 | -11.71 | 0.81 | -1.52 | False |
| NHL | 2024-25 | p_mono_lgbm_tail | edge_ev_gt_0.04 | 1,334 | 96 | 0.4708 | 0.6213 | 0.5017 | -9.24 | -15.25 | -2.91 | -2.90 | False |
| NHL | 2025-26 | p_mono_lgbm_tail | edge_ev_gt_0.04 | 1,066 | 92 | 0.4747 | 0.5989 | 0.4865 | -5.73 | -13.22 | 2.15 | -1.40 | False |
| NHL | 2024-25 | p_mono_xgb_count | edge_ev_gt_0.04 | 1,087 | 96 | 0.5115 | 0.6276 | 0.5177 | -4.32 | -10.37 | 2.44 | -1.30 | False |
| NHL | 2025-26 | p_mono_xgb_count | edge_ev_gt_0.04 | 988 | 92 | 0.4949 | 0.6143 | 0.5090 | -5.88 | -13.17 | 0.99 | -1.60 | False |
| NHL | 2024-25 | p_mono_xgb_tail | edge_ev_gt_0.04 | 1,005 | 96 | 0.4498 | 0.5782 | 0.4720 | -8.02 | -15.48 | -0.12 | -2.14 | False |
| NHL | 2025-26 | p_mono_xgb_tail | edge_ev_gt_0.04 | 798 | 92 | 0.4223 | 0.5548 | 0.4567 | -10.85 | -18.67 | -2.93 | -2.77 | False |
| NHL | 2024-25 | p_param | edge_ev_gt_0.04 | 999 | 96 | 0.4995 | 0.6248 | 0.5156 | -6.19 | -12.61 | 0.23 | -1.81 | False |
| NHL | 2025-26 | p_param | edge_ev_gt_0.04 | 1,013 | 92 | 0.5133 | 0.6186 | 0.5164 | -3.73 | -10.61 | 3.12 | -1.08 | False |
| NHL | 2024-25 | p_prior | edge_ev_gt_0.04 | 1,127 | 96 | 0.5138 | 0.6411 | 0.5257 | -5.30 | -11.12 | 0.94 | -1.70 | False |
| NHL | 2025-26 | p_prior | edge_ev_gt_0.04 | 1,121 | 92 | 0.5263 | 0.6376 | 0.5295 | -3.65 | -9.65 | 2.77 | -1.21 | False |
| NHL | 2024-25 | p_xgb_count | edge_ev_gt_0.04 | 1,134 | 96 | 0.5000 | 0.6265 | 0.5150 | -5.99 | -12.19 | 0.53 | -1.88 | False |
| NHL | 2025-26 | p_xgb_count | edge_ev_gt_0.04 | 1,022 | 92 | 0.5000 | 0.6136 | 0.5043 | -4.06 | -11.42 | 3.07 | -1.06 | False |
| NHL | 2024-25 | p_xgb_resid | edge_ev_gt_0.04 | 758 | 95 | 0.5224 | 0.6277 | 0.5371 | -5.69 | -13.12 | 1.89 | -1.54 | False |
| NHL | 2025-26 | p_xgb_resid | edge_ev_gt_0.04 | 669 | 88 | 0.5022 | 0.6027 | 0.5084 | -4.37 | -12.82 | 3.75 | -1.03 | False |
| NHL | 2024-25 | p_xgb_tail | edge_ev_gt_0.04 | 1,094 | 96 | 0.4616 | 0.5794 | 0.4719 | -5.59 | -12.67 | 1.58 | -1.49 | False |
| NHL | 2025-26 | p_xgb_tail | edge_ev_gt_0.04 | 958 | 92 | 0.4280 | 0.5654 | 0.4640 | -11.02 | -18.15 | -4.45 | -3.12 | False |

### 5b. Market-fair baseline: floor rules and all legs

| sport | test_season | predictor | rule | n | n_games | hit | mean_p | mean_ask | roi_net_pct | roi_net_lo_pct | roi_net_hi_pct | t_cluster_pnl | clears_t3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 2024-25 | fair | all_legs | 270,044 | 439 | 0.7492 | 0.7519 | 0.7583 | -2.61 | -2.90 | -2.30 | -17.18 | False |
| NBA | 2024-25 | fair | floor_0.70 | 167,447 | 439 | 0.8618 | 0.8671 | 0.8671 | -1.47 | -1.79 | -1.13 | -8.76 | False |
| NBA | 2024-25 | fair | floor_0.75 | 144,749 | 439 | 0.8824 | 0.8893 | 0.8893 | -1.50 | -1.80 | -1.19 | -9.32 | False |
| NBA | 2024-25 | fair | floor_0.75_NO | 98,273 | 439 | 0.8895 | 0.9031 | 0.9032 | -2.13 | -2.53 | -1.75 | -10.41 | False |
| NBA | 2024-25 | fair | floor_0.75_YES | 46,476 | 439 | 0.8673 | 0.8600 | 0.8600 | -0.09 | -0.67 | 0.46 | -0.33 | False |
| NBA | 2024-25 | fair | floor_0.80 | 120,705 | 439 | 0.9024 | 0.9120 | 0.9120 | -1.63 | -1.92 | -1.34 | -10.55 | False |
| NBA | 2024-25 | fair | floor_0.85 | 95,509 | 439 | 0.9235 | 0.9349 | 0.9349 | -1.66 | -1.95 | -1.38 | -11.49 | False |
| NBA | 2024-25 | fair | floor_0.85_NO | 71,370 | 439 | 0.9239 | 0.9413 | 0.9413 | -2.24 | -2.59 | -1.90 | -12.62 | False |
| NBA | 2024-25 | fair | floor_0.85_YES | 24,139 | 439 | 0.9221 | 0.9161 | 0.9161 | 0.08 | -0.44 | 0.57 | 0.32 | False |
| NBA | 2024-25 | fair | floor_0.90 | 70,055 | 439 | 0.9429 | 0.9568 | 0.9568 | -1.75 | -2.01 | -1.48 | -13.01 | False |
| NBA | 2025-26 | fair | all_legs | 260,222 | 435 | 0.7499 | 0.7516 | 0.7579 | -2.46 | -2.76 | -2.19 | -16.78 | False |
| NBA | 2025-26 | fair | floor_0.70 | 161,050 | 435 | 0.8623 | 0.8664 | 0.8665 | -1.35 | -1.65 | -1.03 | -8.34 | False |
| NBA | 2025-26 | fair | floor_0.75 | 139,000 | 435 | 0.8836 | 0.8888 | 0.8889 | -1.32 | -1.63 | -1.02 | -8.39 | False |
| NBA | 2025-26 | fair | floor_0.75_NO | 94,287 | 435 | 0.8907 | 0.9026 | 0.9026 | -1.94 | -2.38 | -1.53 | -9.22 | False |
| NBA | 2025-26 | fair | floor_0.75_YES | 44,713 | 435 | 0.8684 | 0.8599 | 0.8599 | 0.04 | -0.54 | 0.61 | 0.15 | False |
| NBA | 2025-26 | fair | floor_0.80 | 115,640 | 435 | 0.9045 | 0.9118 | 0.9118 | -1.38 | -1.67 | -1.11 | -9.22 | False |
| NBA | 2025-26 | fair | floor_0.85 | 91,394 | 435 | 0.9244 | 0.9349 | 0.9349 | -1.56 | -1.84 | -1.29 | -10.95 | False |
| NBA | 2025-26 | fair | floor_0.85_NO | 68,173 | 435 | 0.9240 | 0.9412 | 0.9412 | -2.21 | -2.55 | -1.88 | -12.64 | False |
| NBA | 2025-26 | fair | floor_0.85_YES | 23,221 | 435 | 0.9255 | 0.9164 | 0.9164 | 0.42 | -0.11 | 0.90 | 1.63 | False |
| NBA | 2025-26 | fair | floor_0.90 | 66,954 | 435 | 0.9429 | 0.9568 | 0.9568 | -1.74 | -1.99 | -1.48 | -13.26 | False |
| NCAAB | 2025-26 | fair | all_legs | 33,944 | 5,748 | 0.5000 | 0.5000 | 0.5254 | -7.65 | -7.65 | -7.64 | -1754.41 | False |
| NCAAB | 2025-26 | fair | all_legs | 33,944 | 5,748 | 0.5000 | 0.5000 | 0.5254 | -7.65 | -7.65 | -7.64 | -1754.41 | False |
| NCAAB | 2025-26 | fair | floor_0.70 | 2,816 | 2,816 | 0.8459 | 0.8313 | 0.8649 | -3.06 | -4.53 | -1.65 | -4.05 | False |
| NCAAB | 2025-26 | fair | floor_0.70 | 2,816 | 2,816 | 0.8459 | 0.8313 | 0.8649 | -3.06 | -4.53 | -1.65 | -4.05 | False |
| NCAAB | 2025-26 | fair | floor_0.75 | 2,193 | 2,193 | 0.8792 | 0.8621 | 0.8967 | -2.62 | -4.06 | -1.23 | -3.50 | False |
| NCAAB | 2025-26 | fair | floor_0.75 | 2,193 | 2,193 | 0.8792 | 0.8621 | 0.8967 | -2.62 | -4.06 | -1.23 | -3.50 | False |
| NCAAB | 2025-26 | fair | floor_0.75_YES | 2,189 | 2,189 | 0.8789 | 0.8622 | 0.8968 | -2.66 | -4.15 | -1.23 | -3.54 | False |
| NCAAB | 2025-26 | fair | floor_0.75_YES | 2,189 | 2,189 | 0.8789 | 0.8622 | 0.8968 | -2.66 | -4.15 | -1.23 | -3.54 | False |
| NCAAB | 2025-26 | fair | floor_0.80 | 1,685 | 1,685 | 0.9110 | 0.8888 | 0.9238 | -1.90 | -3.37 | -0.47 | -2.58 | False |
| NCAAB | 2025-26 | fair | floor_0.80 | 1,685 | 1,685 | 0.9110 | 0.8888 | 0.9238 | -1.90 | -3.37 | -0.47 | -2.58 | False |
| NCAAB | 2025-26 | fair | floor_0.85 | 1,218 | 1,218 | 0.9360 | 0.9140 | 0.9485 | -1.67 | -3.07 | -0.30 | -2.29 | False |
| NCAAB | 2025-26 | fair | floor_0.85 | 1,218 | 1,218 | 0.9360 | 0.9140 | 0.9485 | -1.67 | -3.07 | -0.30 | -2.29 | False |
| NCAAB | 2025-26 | fair | floor_0.85_YES | 1,217 | 1,217 | 0.9359 | 0.9141 | 0.9485 | -1.68 | -3.07 | -0.18 | -2.30 | False |
| NCAAB | 2025-26 | fair | floor_0.85_YES | 1,217 | 1,217 | 0.9359 | 0.9141 | 0.9485 | -1.68 | -3.07 | -0.18 | -2.30 | False |
| NCAAB | 2025-26 | fair | floor_0.90 | 751 | 751 | 0.9601 | 0.9380 | 0.9703 | -1.26 | -2.77 | 0.14 | -1.72 | False |
| NCAAB | 2025-26 | fair | floor_0.90 | 751 | 751 | 0.9601 | 0.9380 | 0.9703 | -1.26 | -2.77 | 0.14 | -1.72 | False |
| NFL | 2024-25 | fair | all_legs | 27,650 | 193 | 0.5000 | 0.5000 | 0.5334 | -9.10 | -9.11 | -9.10 | -2152.64 | False |
| NFL | 2024-25 | fair | all_legs | 27,650 | 193 | 0.5000 | 0.5000 | 0.5334 | -9.10 | -9.11 | -9.10 | -2152.64 | False |
| NFL | 2024-25 | fair | floor_0.70 | 1,364 | 189 | 0.7368 | 0.7435 | 0.7997 | -9.13 | -12.33 | -6.04 | -5.74 | False |
| NFL | 2024-25 | fair | floor_0.70 | 1,364 | 189 | 0.7368 | 0.7435 | 0.7997 | -9.13 | -12.33 | -6.04 | -5.74 | False |
| NFL | 2024-25 | fair | floor_0.75 | 592 | 178 | 0.7247 | 0.7652 | 0.8239 | -13.11 | -17.87 | -8.20 | -5.38 | False |
| NFL | 2024-25 | fair | floor_0.75 | 592 | 178 | 0.7247 | 0.7652 | 0.8239 | -13.11 | -17.87 | -8.20 | -5.38 | False |
| NFL | 2024-25 | fair | floor_0.75_NO | 445 | 164 | 0.7236 | 0.7664 | 0.8253 | -13.38 | -19.46 | -8.03 | -4.60 | False |
| NFL | 2024-25 | fair | floor_0.75_NO | 445 | 164 | 0.7236 | 0.7664 | 0.8253 | -13.38 | -19.46 | -8.03 | -4.60 | False |
| NFL | 2024-25 | fair | floor_0.75_YES | 147 | 95 | 0.7279 | 0.7616 | 0.8196 | -12.29 | -21.07 | -3.94 | -2.76 | False |
| NFL | 2024-25 | fair | floor_0.75_YES | 147 | 95 | 0.7279 | 0.7616 | 0.8196 | -12.29 | -21.07 | -3.94 | -2.76 | False |
| NFL | 2025-26 | fair | all_legs | 29,168 | 195 | 0.5000 | 0.5000 | 0.5331 | -9.16 | -9.17 | -9.15 | -1894.44 | False |
| NFL | 2025-26 | fair | all_legs | 29,168 | 195 | 0.5000 | 0.5000 | 0.5331 | -9.16 | -9.17 | -9.15 | -1894.44 | False |
| NHL | 2024-25 | fair | all_legs | 6,070 | 96 | 0.5000 | 0.5000 | 0.5330 | -9.05 | -9.07 | -9.03 | -893.53 | False |
| NHL | 2024-25 | fair | all_legs | 6,070 | 96 | 0.5000 | 0.5000 | 0.5330 | -9.05 | -9.07 | -9.03 | -893.53 | False |
| NHL | 2025-26 | fair | all_legs | 6,186 | 92 | 0.5000 | 0.5000 | 0.5333 | -9.10 | -9.11 | -9.09 | -1548.11 | False |
| NHL | 2025-26 | fair | all_legs | 6,186 | 92 | 0.5000 | 0.5000 | 0.5333 | -9.10 | -9.11 | -9.09 | -1548.11 | False |

### 5c. All cells clearing t >= 3.0 with positive net ROI (n >= 100)

| sport | test_season | predictor | rule | n | n_games | hit | mean_p | mean_ask | roi_net_pct | roi_net_lo_pct | roi_net_hi_pct | t_cluster_pnl | clears_t3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 2024-25 | hgb_l | edge_ev_gt_0.02 | 45,295 | 439 | 0.7775 | 0.8163 | 0.7537 | 1.55 | 0.76 | 2.40 | 3.77 | True |
| NBA | 2024-25 | hgb_l | edge_ev_gt_0.04 | 24,696 | 439 | 0.7734 | 0.8218 | 0.7406 | 2.68 | 1.51 | 3.85 | 4.51 | True |
| NBA | 2024-25 | hgb_l | edge_ev_gt_0.06 | 12,817 | 438 | 0.7682 | 0.8264 | 0.7264 | 3.88 | 2.22 | 5.62 | 4.55 | True |
| NBA | 2024-25 | hgb_l | floor_0.85_YES | 27,462 | 439 | 0.9183 | 0.9232 | 0.8979 | 1.57 | 1.10 | 2.02 | 6.41 | True |
| NBA | 2025-26 | hgb_l | edge_ev_gt_0.02 | 39,273 | 435 | 0.7978 | 0.8219 | 0.7633 | 2.93 | 2.12 | 3.72 | 6.82 | True |
| NBA | 2025-26 | hgb_l | edge_ev_gt_0.04 | 19,664 | 435 | 0.8031 | 0.8320 | 0.7553 | 4.65 | 3.45 | 5.72 | 7.80 | True |
| NBA | 2025-26 | hgb_l | edge_ev_gt_0.06 | 9,171 | 432 | 0.7950 | 0.8365 | 0.7412 | 5.45 | 3.72 | 7.11 | 6.35 | True |
| NBA | 2025-26 | hgb_l | floor_0.85_YES | 26,411 | 435 | 0.9206 | 0.9244 | 0.8992 | 1.69 | 1.19 | 2.16 | 6.70 | True |
| NBA | 2024-25 | hgb_m | edge_ev_gt_0.02 | 38,946 | 439 | 0.7797 | 0.8093 | 0.7494 | 2.38 | 1.52 | 3.27 | 5.14 | True |
| NBA | 2024-25 | hgb_m | edge_ev_gt_0.04 | 20,038 | 439 | 0.7765 | 0.8139 | 0.7359 | 3.73 | 2.27 | 5.08 | 5.52 | True |
| NBA | 2024-25 | hgb_m | edge_ev_gt_0.06 | 9,572 | 437 | 0.7638 | 0.8173 | 0.7210 | 4.03 | 2.15 | 5.89 | 3.98 | True |
| NBA | 2024-25 | hgb_m | floor_0.85_YES | 26,879 | 439 | 0.9200 | 0.9221 | 0.9004 | 1.50 | 1.01 | 1.97 | 6.12 | True |
| NBA | 2025-26 | hgb_m | edge_ev_gt_0.02 | 34,906 | 435 | 0.8050 | 0.8221 | 0.7659 | 3.52 | 2.74 | 4.36 | 8.18 | True |
| NBA | 2025-26 | hgb_m | edge_ev_gt_0.04 | 16,282 | 435 | 0.8166 | 0.8360 | 0.7618 | 5.54 | 4.34 | 6.68 | 9.38 | True |
| NBA | 2025-26 | hgb_m | edge_ev_gt_0.06 | 6,910 | 426 | 0.8149 | 0.8427 | 0.7495 | 6.95 | 5.22 | 8.72 | 7.93 | True |
| NBA | 2025-26 | hgb_m | floor_0.85_YES | 26,135 | 435 | 0.9229 | 0.9239 | 0.9008 | 1.78 | 1.32 | 2.28 | 7.18 | True |
| NBA | 2024-25 | hgb_m_nomkt | edge_ev_gt_0.04 | 32,595 | 439 | 0.7160 | 0.7742 | 0.6903 | 1.72 | 0.68 | 2.79 | 3.23 | True |
| NBA | 2024-25 | hgb_m_nomkt | edge_ev_gt_0.06 | 17,726 | 439 | 0.7094 | 0.7776 | 0.6755 | 2.89 | 1.39 | 4.38 | 3.99 | True |
| NBA | 2024-25 | hgb_m_nomkt | floor_0.85_YES | 26,591 | 439 | 0.9188 | 0.9217 | 0.8982 | 1.60 | 1.11 | 2.09 | 6.58 | True |
| NBA | 2025-26 | hgb_m_nomkt | edge_ev_gt_0.04 | 28,152 | 435 | 0.7312 | 0.7814 | 0.7011 | 2.35 | 1.31 | 3.48 | 4.10 | True |
| NBA | 2025-26 | hgb_m_nomkt | edge_ev_gt_0.06 | 13,804 | 435 | 0.7291 | 0.7880 | 0.6887 | 3.80 | 2.43 | 5.30 | 4.84 | True |
| NBA | 2025-26 | hgb_m_nomkt | floor_0.85_YES | 26,369 | 435 | 0.9205 | 0.9234 | 0.8974 | 1.87 | 1.41 | 2.33 | 7.59 | True |
| NBA | 2024-25 | hgb_reg | edge_ev_gt_0.02 | 34,710 | 439 | 0.7874 | 0.8078 | 0.7511 | 3.18 | 2.17 | 4.02 | 6.78 | True |
| NBA | 2024-25 | hgb_reg | edge_ev_gt_0.04 | 16,376 | 439 | 0.7937 | 0.8143 | 0.7396 | 5.51 | 4.12 | 6.80 | 7.69 | True |
| NBA | 2024-25 | hgb_reg | edge_ev_gt_0.06 | 7,128 | 436 | 0.7817 | 0.8146 | 0.7223 | 6.30 | 4.04 | 8.47 | 5.38 | True |
| NBA | 2024-25 | hgb_reg | floor_0.85_YES | 26,340 | 439 | 0.9226 | 0.9220 | 0.9027 | 1.53 | 1.06 | 1.99 | 6.50 | True |
| NBA | 2025-26 | hgb_reg | edge_ev_gt_0.02 | 31,362 | 435 | 0.8160 | 0.8272 | 0.7732 | 3.99 | 3.18 | 4.86 | 9.15 | True |
| NBA | 2025-26 | hgb_reg | edge_ev_gt_0.04 | 13,740 | 435 | 0.8292 | 0.8457 | 0.7741 | 5.54 | 4.31 | 6.88 | 8.97 | True |
| NBA | 2025-26 | hgb_reg | edge_ev_gt_0.06 | 5,311 | 423 | 0.8366 | 0.8586 | 0.7684 | 7.20 | 5.37 | 9.15 | 7.50 | True |
| NBA | 2025-26 | hgb_reg | floor_0.85_YES | 25,974 | 435 | 0.9223 | 0.9238 | 0.9014 | 1.65 | 1.13 | 2.11 | 6.67 | True |
| NBA | 2024-25 | hgb_s | edge_ev_gt_0.02 | 25,055 | 439 | 0.7935 | 0.8080 | 0.7548 | 3.48 | 2.36 | 4.51 | 6.05 | True |
| NBA | 2024-25 | hgb_s | edge_ev_gt_0.04 | 10,584 | 439 | 0.7974 | 0.8152 | 0.7450 | 5.31 | 3.60 | 7.10 | 6.17 | True |
| NBA | 2024-25 | hgb_s | edge_ev_gt_0.06 | 3,629 | 421 | 0.8115 | 0.8196 | 0.7313 | 9.09 | 6.52 | 11.77 | 6.91 | True |
| NBA | 2024-25 | hgb_s | floor_0.85_YES | 25,757 | 439 | 0.9244 | 0.9207 | 0.9055 | 1.43 | 0.95 | 1.88 | 6.05 | True |
| NBA | 2025-26 | hgb_s | edge_ev_gt_0.02 | 23,404 | 435 | 0.8287 | 0.8337 | 0.7831 | 4.34 | 3.46 | 5.27 | 9.14 | True |
| NBA | 2025-26 | hgb_s | edge_ev_gt_0.04 | 8,687 | 430 | 0.8523 | 0.8577 | 0.7887 | 6.58 | 5.28 | 7.91 | 9.60 | True |
| NBA | 2025-26 | hgb_s | edge_ev_gt_0.06 | 2,973 | 407 | 0.8708 | 0.8708 | 0.7831 | 9.62 | 7.33 | 11.71 | 8.86 | True |
| NBA | 2025-26 | hgb_s | floor_0.85_YES | 25,340 | 435 | 0.9246 | 0.9229 | 0.9045 | 1.56 | 1.09 | 2.06 | 6.40 | True |
| NBA | 2024-25 | logit | edge_ev_gt_0.02 | 16,440 | 439 | 0.6861 | 0.7062 | 0.6519 | 2.86 | 1.39 | 4.37 | 3.68 | True |
| NBA | 2024-25 | logit | edge_ev_gt_0.04 | 6,145 | 384 | 0.6955 | 0.7246 | 0.6517 | 4.27 | 1.53 | 6.90 | 3.04 | True |
| NBA | 2024-25 | logit | floor_0.85_YES | 22,546 | 439 | 0.9305 | 0.9090 | 0.9177 | 0.82 | 0.35 | 1.28 | 3.42 | True |
| NBA | 2025-26 | logit | edge_ev_gt_0.02 | 17,387 | 432 | 0.7065 | 0.7249 | 0.6696 | 3.23 | 1.85 | 4.49 | 4.66 | True |
| NBA | 2025-26 | logit | edge_ev_gt_0.04 | 6,515 | 378 | 0.7144 | 0.7374 | 0.6615 | 5.57 | 3.10 | 7.90 | 4.48 | True |
| NBA | 2025-26 | logit | floor_0.85_YES | 23,274 | 435 | 0.9281 | 0.9103 | 0.9132 | 1.03 | 0.54 | 1.54 | 4.12 | True |
| NBA | 2024-25 | logit_nomkt | floor_0.85_YES | 24,637 | 439 | 0.9052 | 0.8994 | 0.8874 | 1.25 | 0.69 | 1.79 | 4.56 | True |
| NBA | 2025-26 | logit_nomkt | floor_0.85_YES | 24,987 | 435 | 0.9043 | 0.9001 | 0.8846 | 1.44 | 0.90 | 2.04 | 4.89 | True |
| NFL | 2024-25 | hgb_l | floor_0.75_NO | 1,269 | 188 | 0.7447 | 0.8422 | 0.6767 | 7.79 | 2.68 | 12.35 | 3.02 | True |
| NFL | 2024-25 | hgb_l | floor_0.85_NO | 538 | 164 | 0.7918 | 0.9035 | 0.7042 | 10.33 | 3.83 | 16.39 | 3.26 | True |
| NFL | 2024-25 | hgb_l | floor_0.90 | 321 | 140 | 0.8287 | 0.9315 | 0.7367 | 10.59 | 4.31 | 16.94 | 3.20 | True |
| NFL | 2025-26 | hgb_l | edge_ev_gt_0.02 | 3,111 | 195 | 0.6075 | 0.6194 | 0.5388 | 9.29 | 4.89 | 13.61 | 4.17 | True |
| NFL | 2025-26 | hgb_l | edge_ev_gt_0.04 | 2,005 | 194 | 0.6244 | 0.6387 | 0.5393 | 12.24 | 6.50 | 17.72 | 4.59 | True |
| NFL | 2025-26 | hgb_l | edge_ev_gt_0.06 | 1,265 | 191 | 0.6585 | 0.6581 | 0.5394 | 18.34 | 12.08 | 24.20 | 5.73 | True |
| NFL | 2025-26 | hgb_l | floor_0.70 | 434 | 158 | 0.7512 | 0.7599 | 0.6494 | 12.97 | 6.55 | 19.21 | 3.80 | True |
| NFL | 2024-25 | hgb_m | edge_ev_gt_0.06 | 2,999 | 192 | 0.5779 | 0.6667 | 0.5121 | 9.37 | 4.77 | 13.37 | 4.01 | True |
| NFL | 2024-25 | hgb_m | floor_0.85 | 399 | 154 | 0.8246 | 0.8918 | 0.7432 | 9.10 | 3.03 | 14.53 | 3.11 | True |
| NFL | 2024-25 | hgb_m | floor_0.85_NO | 322 | 143 | 0.8292 | 0.8936 | 0.7319 | 11.34 | 4.61 | 17.97 | 3.30 | True |
| NFL | 2025-26 | hgb_m | edge_ev_gt_0.02 | 3,808 | 194 | 0.6397 | 0.6393 | 0.5352 | 15.81 | 11.73 | 19.85 | 7.52 | True |
| NFL | 2025-26 | hgb_m | edge_ev_gt_0.04 | 2,725 | 194 | 0.6745 | 0.6628 | 0.5357 | 22.00 | 16.91 | 26.79 | 8.76 | True |
| NFL | 2025-26 | hgb_m | edge_ev_gt_0.06 | 2,048 | 192 | 0.6953 | 0.6821 | 0.5351 | 25.90 | 20.16 | 31.83 | 8.53 | True |
| NFL | 2025-26 | hgb_m | floor_0.70 | 859 | 168 | 0.7707 | 0.7653 | 0.5903 | 27.00 | 19.48 | 34.15 | 7.61 | True |
| NFL | 2025-26 | hgb_m | floor_0.75 | 445 | 131 | 0.8090 | 0.8044 | 0.6032 | 30.60 | 21.03 | 38.55 | 6.89 | True |
| NFL | 2025-26 | hgb_m | floor_0.75_NO | 414 | 121 | 0.8116 | 0.8061 | 0.5974 | 32.25 | 22.78 | 40.93 | 6.94 | True |
| NFL | 2025-26 | hgb_m | floor_0.80 | 197 | 86 | 0.8426 | 0.8448 | 0.6183 | 32.89 | 19.63 | 43.65 | 5.61 | True |
| NFL | 2024-25 | hgb_m_nomkt | floor_0.75_NO | 1,573 | 181 | 0.6879 | 0.8369 | 0.6014 | 11.45 | 4.25 | 18.01 | 3.27 | True |
| NFL | 2024-25 | hgb_m_nomkt | floor_0.80 | 1,268 | 173 | 0.7011 | 0.8633 | 0.5954 | 14.71 | 6.50 | 22.48 | 3.66 | True |
| NFL | 2024-25 | hgb_m_nomkt | floor_0.85 | 653 | 140 | 0.7580 | 0.9020 | 0.5871 | 25.70 | 14.79 | 34.79 | 5.15 | True |
| NFL | 2024-25 | hgb_m_nomkt | floor_0.85_NO | 586 | 130 | 0.7799 | 0.9042 | 0.5843 | 29.88 | 19.85 | 40.60 | 5.70 | True |
| NFL | 2024-25 | hgb_m_nomkt | floor_0.90 | 289 | 72 | 0.8270 | 0.9385 | 0.5795 | 38.86 | 25.61 | 51.05 | 6.13 | True |
| NFL | 2025-26 | hgb_m_nomkt | edge_ev_gt_0.04 | 6,537 | 195 | 0.5767 | 0.6717 | 0.5238 | 6.59 | 2.60 | 10.54 | 3.24 | True |
| NFL | 2025-26 | hgb_m_nomkt | edge_ev_gt_0.06 | 5,272 | 195 | 0.5763 | 0.6904 | 0.5230 | 6.64 | 2.68 | 10.79 | 3.02 | True |
| NFL | 2025-26 | hgb_m_nomkt | floor_0.70 | 2,124 | 192 | 0.6469 | 0.7784 | 0.5469 | 14.69 | 8.34 | 21.14 | 4.55 | True |
| NFL | 2025-26 | hgb_m_nomkt | floor_0.75 | 1,209 | 168 | 0.6758 | 0.8203 | 0.5444 | 20.33 | 11.45 | 29.25 | 4.40 | True |
| NFL | 2025-26 | hgb_m_nomkt | floor_0.75_NO | 958 | 152 | 0.7453 | 0.8246 | 0.5442 | 32.78 | 22.70 | 41.56 | 6.71 | True |
| NFL | 2025-26 | hgb_m_nomkt | floor_0.80 | 642 | 130 | 0.7165 | 0.8624 | 0.5401 | 28.56 | 15.20 | 40.91 | 4.45 | True |
| NFL | 2025-26 | hgb_m_nomkt | floor_0.85 | 343 | 73 | 0.8047 | 0.8963 | 0.5380 | 44.92 | 28.76 | 59.92 | 5.52 | True |
| NFL | 2025-26 | hgb_m_nomkt | floor_0.85_NO | 297 | 68 | 0.8822 | 0.8981 | 0.5372 | 59.09 | 43.22 | 71.46 | 8.60 | True |
| NFL | 2025-26 | hgb_m_nomkt | floor_0.90 | 141 | 38 | 0.8723 | 0.9314 | 0.5379 | 57.12 | 36.21 | 74.62 | 5.78 | True |
| NFL | 2024-25 | hgb_reg | edge_ev_gt_0.06 | 2,803 | 191 | 0.5633 | 0.6365 | 0.4933 | 10.48 | 5.14 | 15.54 | 3.95 | True |
| NFL | 2024-25 | hgb_reg | floor_0.85 | 115 | 72 | 0.8609 | 0.8695 | 0.7199 | 17.40 | 5.58 | 27.32 | 3.29 | True |
| NFL | 2024-25 | hgb_reg | floor_0.85_NO | 107 | 65 | 0.8598 | 0.8706 | 0.7166 | 17.76 | 6.87 | 28.34 | 3.17 | True |
| NFL | 2025-26 | hgb_reg | edge_ev_gt_0.02 | 2,989 | 194 | 0.6327 | 0.6165 | 0.5338 | 14.84 | 10.54 | 19.70 | 6.16 | True |
| NFL | 2025-26 | hgb_reg | edge_ev_gt_0.04 | 2,012 | 194 | 0.6690 | 0.6329 | 0.5329 | 21.63 | 16.06 | 27.23 | 7.58 | True |
| NFL | 2025-26 | hgb_reg | edge_ev_gt_0.06 | 1,332 | 187 | 0.7012 | 0.6475 | 0.5305 | 28.04 | 21.76 | 34.37 | 8.83 | True |
| NFL | 2025-26 | hgb_reg | floor_0.70 | 401 | 153 | 0.7631 | 0.7511 | 0.6493 | 14.78 | 8.07 | 21.88 | 4.15 | True |
| NFL | 2024-25 | hgb_s | edge_ev_gt_0.02 | 3,934 | 191 | 0.5501 | 0.6048 | 0.4976 | 7.00 | 2.55 | 10.95 | 3.13 | True |
| NFL | 2024-25 | hgb_s | edge_ev_gt_0.04 | 2,731 | 190 | 0.5617 | 0.6206 | 0.4865 | 11.71 | 6.41 | 16.63 | 4.30 | True |
| NFL | 2024-25 | hgb_s | edge_ev_gt_0.06 | 1,965 | 190 | 0.5878 | 0.6408 | 0.4800 | 18.42 | 11.75 | 24.60 | 5.56 | True |
| NFL | 2024-25 | hgb_s | floor_0.70 | 1,752 | 191 | 0.7506 | 0.7726 | 0.6908 | 6.50 | 2.24 | 10.62 | 3.01 | True |
| NFL | 2024-25 | hgb_s | floor_0.75 | 996 | 185 | 0.7821 | 0.8090 | 0.6898 | 11.15 | 5.53 | 16.24 | 4.25 | True |
| NFL | 2024-25 | hgb_s | floor_0.75_NO | 833 | 177 | 0.7923 | 0.8133 | 0.6721 | 15.43 | 9.32 | 21.22 | 5.15 | True |
| NFL | 2024-25 | hgb_s | floor_0.80 | 477 | 150 | 0.8113 | 0.8473 | 0.6824 | 16.49 | 8.75 | 23.47 | 4.51 | True |
| NFL | 2024-25 | hgb_s | floor_0.85 | 194 | 91 | 0.8866 | 0.8827 | 0.6850 | 26.83 | 18.73 | 33.91 | 6.76 | True |
| NFL | 2024-25 | hgb_s | floor_0.85_NO | 192 | 89 | 0.8854 | 0.8828 | 0.6837 | 26.89 | 17.42 | 34.41 | 6.69 | True |
| NFL | 2025-26 | hgb_s | edge_ev_gt_0.02 | 1,331 | 189 | 0.7010 | 0.6058 | 0.5373 | 26.44 | 19.95 | 31.95 | 8.13 | True |
| NFL | 2025-26 | hgb_s | edge_ev_gt_0.04 | 725 | 166 | 0.7462 | 0.6261 | 0.5394 | 34.11 | 26.34 | 41.57 | 8.65 | True |
| NFL | 2025-26 | hgb_s | edge_ev_gt_0.06 | 412 | 131 | 0.7743 | 0.6477 | 0.5450 | 37.78 | 26.84 | 46.95 | 7.55 | True |
| NFL | 2025-26 | p_lgbm_count | floor_0.75_NO | 764 | 153 | 0.7330 | 0.8347 | 0.5549 | 28.16 | 17.29 | 37.90 | 5.53 | True |
| NFL | 2025-26 | p_lgbm_count | floor_0.85_NO | 270 | 101 | 0.7481 | 0.9145 | 0.5634 | 28.94 | 12.32 | 44.67 | 3.46 | True |
| NFL | 2025-26 | p_lgbm_count | floor_0.90 | 430 | 126 | 0.7070 | 0.9363 | 0.5511 | 24.43 | 9.28 | 38.76 | 3.08 | True |
| NFL | 2024-25 | p_lgbm_resid | floor_0.75 | 1,659 | 190 | 0.7173 | 0.8123 | 0.6484 | 8.15 | 3.21 | 13.52 | 3.05 | True |
| NFL | 2024-25 | p_lgbm_resid | floor_0.75_NO | 1,334 | 187 | 0.7294 | 0.8189 | 0.6371 | 11.85 | 5.63 | 17.92 | 3.78 | True |
| NFL | 2024-25 | p_lgbm_resid | floor_0.80 | 819 | 168 | 0.7717 | 0.8539 | 0.6296 | 19.68 | 11.44 | 26.63 | 5.15 | True |
| NFL | 2024-25 | p_lgbm_resid | floor_0.85 | 366 | 91 | 0.8443 | 0.8928 | 0.5980 | 37.53 | 25.83 | 48.17 | 6.47 | True |
| NFL | 2024-25 | p_lgbm_resid | floor_0.85_NO | 358 | 84 | 0.8492 | 0.8934 | 0.5939 | 39.24 | 26.87 | 49.90 | 6.65 | True |
| NFL | 2024-25 | p_lgbm_resid | floor_0.90 | 145 | 38 | 0.9034 | 0.9249 | 0.5843 | 50.45 | 31.89 | 63.98 | 6.38 | True |
| NFL | 2025-26 | p_lgbm_resid | edge_ev_gt_0.02 | 6,394 | 194 | 0.5943 | 0.6425 | 0.5322 | 8.16 | 4.33 | 12.00 | 4.15 | True |
| NFL | 2025-26 | p_lgbm_resid | edge_ev_gt_0.04 | 4,746 | 194 | 0.6085 | 0.6649 | 0.5325 | 10.68 | 5.92 | 15.16 | 4.73 | True |
| NFL | 2025-26 | p_lgbm_resid | edge_ev_gt_0.06 | 3,554 | 193 | 0.6258 | 0.6868 | 0.5323 | 13.85 | 8.37 | 19.32 | 5.21 | True |
| NFL | 2025-26 | p_lgbm_resid | floor_0.70 | 1,391 | 179 | 0.7311 | 0.7727 | 0.5634 | 26.00 | 19.12 | 33.11 | 7.10 | True |
| NFL | 2025-26 | p_lgbm_resid | floor_0.75 | 777 | 144 | 0.7889 | 0.8127 | 0.5600 | 36.74 | 27.51 | 44.63 | 8.58 | True |
| NFL | 2025-26 | p_lgbm_resid | floor_0.75_NO | 745 | 140 | 0.7946 | 0.8145 | 0.5576 | 38.29 | 29.63 | 46.56 | 8.72 | True |
| NFL | 2025-26 | p_lgbm_resid | floor_0.80 | 398 | 94 | 0.8668 | 0.8501 | 0.5572 | 50.97 | 40.75 | 60.68 | 10.66 | True |
| NFL | 2025-26 | p_lgbm_resid | floor_0.85 | 166 | 47 | 0.9157 | 0.8889 | 0.5516 | 61.02 | 47.89 | 70.88 | 11.10 | True |
| NFL | 2025-26 | p_lgbm_resid | floor_0.85_NO | 166 | 47 | 0.9157 | 0.8889 | 0.5516 | 61.02 | 47.89 | 70.88 | 11.10 | True |
| NFL | 2024-25 | p_lgbm_tail | floor_0.75 | 1,252 | 184 | 0.7356 | 0.8146 | 0.6177 | 16.21 | 9.45 | 22.58 | 4.85 | True |
| NFL | 2024-25 | p_lgbm_tail | floor_0.75_NO | 1,077 | 170 | 0.7419 | 0.8209 | 0.6094 | 18.70 | 11.10 | 26.01 | 4.82 | True |
| NFL | 2024-25 | p_lgbm_tail | floor_0.80 | 627 | 135 | 0.8054 | 0.8585 | 0.5957 | 31.69 | 21.21 | 40.03 | 6.96 | True |
| NFL | 2024-25 | p_lgbm_tail | floor_0.85 | 324 | 75 | 0.8457 | 0.8923 | 0.5713 | 43.91 | 31.95 | 54.94 | 7.09 | True |
| NFL | 2024-25 | p_lgbm_tail | floor_0.85_NO | 323 | 74 | 0.8452 | 0.8924 | 0.5705 | 44.01 | 31.40 | 55.99 | 7.08 | True |
| NFL | 2024-25 | p_lgbm_tail | floor_0.90 | 122 | 33 | 0.9016 | 0.9245 | 0.5606 | 56.25 | 40.43 | 69.42 | 7.45 | True |
| NFL | 2025-26 | p_lgbm_tail | edge_ev_gt_0.02 | 6,771 | 195 | 0.5764 | 0.6338 | 0.5225 | 6.78 | 3.27 | 10.53 | 3.57 | True |
| NFL | 2025-26 | p_lgbm_tail | edge_ev_gt_0.04 | 5,137 | 195 | 0.5898 | 0.6523 | 0.5206 | 9.66 | 5.66 | 14.01 | 4.55 | True |
| NFL | 2025-26 | p_lgbm_tail | edge_ev_gt_0.06 | 3,853 | 195 | 0.6110 | 0.6722 | 0.5188 | 13.97 | 8.80 | 18.78 | 5.52 | True |
| NFL | 2025-26 | p_lgbm_tail | floor_0.70 | 1,259 | 178 | 0.7562 | 0.7728 | 0.5538 | 32.47 | 25.28 | 39.03 | 8.96 | True |
| NFL | 2025-26 | p_lgbm_tail | floor_0.75 | 689 | 133 | 0.8215 | 0.8140 | 0.5484 | 45.26 | 34.38 | 54.29 | 9.18 | True |
| NFL | 2025-26 | p_lgbm_tail | floor_0.75_NO | 662 | 125 | 0.8293 | 0.8159 | 0.5473 | 46.92 | 36.33 | 55.77 | 9.97 | True |
| NFL | 2025-26 | p_lgbm_tail | floor_0.80 | 375 | 82 | 0.8427 | 0.8488 | 0.5441 | 50.13 | 38.24 | 61.99 | 8.14 | True |
| NFL | 2025-26 | p_lgbm_tail | floor_0.85 | 147 | 40 | 0.9524 | 0.8886 | 0.5435 | 69.84 | 59.81 | 77.25 | 15.74 | True |
| NFL | 2025-26 | p_lgbm_tail | floor_0.85_NO | 147 | 40 | 0.9524 | 0.8886 | 0.5435 | 69.84 | 59.81 | 77.25 | 15.74 | True |
| NFL | 2024-25 | p_logit | edge_ev_gt_0.04 | 4,913 | 193 | 0.5109 | 0.5836 | 0.4578 | 7.69 | 3.23 | 11.95 | 3.42 | True |
| NFL | 2024-25 | p_logit | edge_ev_gt_0.06 | 3,697 | 193 | 0.5007 | 0.5862 | 0.4409 | 9.47 | 4.10 | 14.35 | 3.64 | True |
| NFL | 2025-26 | p_logit | edge_ev_gt_0.02 | 6,088 | 195 | 0.5744 | 0.5997 | 0.5104 | 8.85 | 4.94 | 12.83 | 4.40 | True |
| NFL | 2025-26 | p_logit | edge_ev_gt_0.04 | 4,341 | 195 | 0.5881 | 0.6122 | 0.5058 | 12.42 | 7.96 | 16.82 | 5.40 | True |
| NFL | 2025-26 | p_logit | edge_ev_gt_0.06 | 2,938 | 194 | 0.6011 | 0.6242 | 0.4989 | 16.44 | 11.17 | 21.42 | 6.12 | True |
| NFL | 2025-26 | p_logit | floor_0.70 | 259 | 80 | 0.8031 | 0.7361 | 0.5499 | 41.67 | 24.09 | 55.68 | 5.14 | True |
| NFL | 2024-25 | p_logit_resid | edge_ev_gt_0.02 | 5,205 | 192 | 0.5775 | 0.5926 | 0.5102 | 9.56 | 4.50 | 14.32 | 4.03 | True |
| NFL | 2024-25 | p_logit_resid | edge_ev_gt_0.04 | 3,538 | 191 | 0.5978 | 0.6074 | 0.5080 | 13.87 | 8.26 | 19.37 | 4.86 | True |
| NFL | 2024-25 | p_logit_resid | edge_ev_gt_0.06 | 2,301 | 183 | 0.6206 | 0.6195 | 0.5025 | 19.48 | 12.53 | 26.21 | 5.44 | True |
| NFL | 2025-26 | p_logit_resid | edge_ev_gt_0.02 | 5,504 | 194 | 0.6146 | 0.6120 | 0.5308 | 12.15 | 7.82 | 16.41 | 5.23 | True |
| NFL | 2025-26 | p_logit_resid | edge_ev_gt_0.04 | 3,706 | 194 | 0.6427 | 0.6283 | 0.5303 | 17.38 | 12.34 | 22.44 | 6.52 | True |
| NFL | 2025-26 | p_logit_resid | edge_ev_gt_0.06 | 2,263 | 188 | 0.6783 | 0.6457 | 0.5278 | 24.43 | 18.53 | 30.62 | 7.48 | True |
| NFL | 2025-26 | p_logit_resid | floor_0.70 | 504 | 158 | 0.7520 | 0.7429 | 0.6200 | 18.25 | 7.98 | 27.00 | 3.80 | True |
| NFL | 2025-26 | p_logit_resid | floor_0.75 | 181 | 94 | 0.8674 | 0.7840 | 0.6472 | 30.93 | 18.33 | 41.18 | 5.57 | True |
| NFL | 2025-26 | p_logit_resid | floor_0.75_NO | 170 | 90 | 0.8882 | 0.7852 | 0.6503 | 33.48 | 22.65 | 42.84 | 6.61 | True |
| NFL | 2025-26 | p_mono_lgbm_count | floor_0.75_NO | 677 | 157 | 0.7253 | 0.8355 | 0.5597 | 25.77 | 16.36 | 35.68 | 5.11 | True |
| NFL | 2024-25 | p_mono_lgbm_tail | floor_0.70 | 2,387 | 191 | 0.6938 | 0.7735 | 0.6343 | 6.84 | 2.43 | 10.95 | 3.15 | True |
| NFL | 2024-25 | p_mono_lgbm_tail | floor_0.75 | 1,358 | 188 | 0.7526 | 0.8112 | 0.6277 | 17.09 | 11.69 | 22.38 | 6.10 | True |
| NFL | 2024-25 | p_mono_lgbm_tail | floor_0.75_NO | 1,166 | 180 | 0.7667 | 0.8157 | 0.6204 | 20.59 | 14.17 | 26.82 | 6.36 | True |
| NFL | 2024-25 | p_mono_lgbm_tail | floor_0.80 | 685 | 162 | 0.8000 | 0.8490 | 0.6167 | 26.58 | 18.87 | 34.21 | 6.79 | True |
| NFL | 2024-25 | p_mono_lgbm_tail | floor_0.85 | 303 | 100 | 0.8581 | 0.8845 | 0.6049 | 38.27 | 27.91 | 48.99 | 7.29 | True |
| NFL | 2024-25 | p_mono_lgbm_tail | floor_0.85_NO | 299 | 97 | 0.8562 | 0.8848 | 0.6030 | 38.37 | 27.78 | 48.91 | 7.21 | True |
| NFL | 2025-26 | p_mono_lgbm_tail | edge_ev_gt_0.02 | 6,451 | 195 | 0.5760 | 0.6361 | 0.5235 | 6.52 | 2.72 | 10.78 | 3.27 | True |
| NFL | 2025-26 | p_mono_lgbm_tail | edge_ev_gt_0.04 | 4,906 | 195 | 0.5826 | 0.6555 | 0.5222 | 7.99 | 3.50 | 12.36 | 3.45 | True |
| NFL | 2025-26 | p_mono_lgbm_tail | edge_ev_gt_0.06 | 3,703 | 194 | 0.6057 | 0.6757 | 0.5209 | 12.55 | 7.46 | 17.44 | 4.65 | True |
| NFL | 2025-26 | p_mono_lgbm_tail | floor_0.70 | 1,262 | 181 | 0.7393 | 0.7736 | 0.5571 | 28.77 | 20.87 | 36.19 | 7.58 | True |
| NFL | 2025-26 | p_mono_lgbm_tail | floor_0.75 | 699 | 141 | 0.8069 | 0.8146 | 0.5513 | 41.96 | 33.40 | 50.61 | 9.16 | True |
| NFL | 2025-26 | p_mono_lgbm_tail | floor_0.75_NO | 683 | 138 | 0.8126 | 0.8157 | 0.5502 | 43.25 | 34.07 | 52.24 | 9.34 | True |
| NFL | 2025-26 | p_mono_lgbm_tail | floor_0.80 | 383 | 102 | 0.8590 | 0.8503 | 0.5472 | 52.23 | 40.32 | 62.93 | 9.24 | True |
| NFL | 2025-26 | p_mono_lgbm_tail | floor_0.85 | 156 | 44 | 0.9551 | 0.8878 | 0.5495 | 68.55 | 56.53 | 76.71 | 13.53 | True |
| NFL | 2025-26 | p_mono_lgbm_tail | floor_0.85_NO | 156 | 44 | 0.9551 | 0.8878 | 0.5495 | 68.55 | 56.53 | 76.71 | 13.53 | True |
| NFL | 2025-26 | p_mono_xgb_count | floor_0.75_NO | 629 | 159 | 0.7154 | 0.8320 | 0.5609 | 23.81 | 14.14 | 32.64 | 4.97 | True |
| NFL | 2024-25 | p_mono_xgb_tail | floor_0.70 | 1,766 | 190 | 0.7271 | 0.7601 | 0.6450 | 10.21 | 4.86 | 14.92 | 4.04 | True |
| NFL | 2024-25 | p_mono_xgb_tail | floor_0.75 | 901 | 173 | 0.7736 | 0.7943 | 0.6310 | 19.75 | 13.75 | 26.12 | 5.80 | True |
| NFL | 2024-25 | p_mono_xgb_tail | floor_0.75_NO | 832 | 163 | 0.7837 | 0.7962 | 0.6293 | 21.59 | 14.48 | 29.15 | 5.89 | True |
| NFL | 2024-25 | p_mono_xgb_tail | floor_0.80 | 343 | 105 | 0.8397 | 0.8317 | 0.6208 | 31.98 | 19.88 | 41.67 | 5.94 | True |
| NFL | 2025-26 | p_mono_xgb_tail | edge_ev_gt_0.02 | 5,486 | 194 | 0.5868 | 0.6284 | 0.5197 | 9.26 | 5.38 | 13.44 | 4.45 | True |
| NFL | 2025-26 | p_mono_xgb_tail | edge_ev_gt_0.04 | 3,885 | 194 | 0.6095 | 0.6521 | 0.5178 | 13.91 | 9.14 | 18.88 | 5.62 | True |
| NFL | 2025-26 | p_mono_xgb_tail | edge_ev_gt_0.06 | 2,846 | 193 | 0.6367 | 0.6748 | 0.5157 | 19.45 | 13.25 | 24.89 | 6.65 | True |
| NFL | 2025-26 | p_mono_xgb_tail | floor_0.70 | 1,083 | 174 | 0.7461 | 0.7698 | 0.5547 | 30.51 | 22.73 | 37.79 | 7.83 | True |
| NFL | 2025-26 | p_mono_xgb_tail | floor_0.75 | 614 | 131 | 0.7964 | 0.8056 | 0.5482 | 40.90 | 30.89 | 50.48 | 8.14 | True |
| NFL | 2025-26 | p_mono_xgb_tail | floor_0.75_NO | 613 | 130 | 0.7961 | 0.8056 | 0.5480 | 40.88 | 30.31 | 50.72 | 8.12 | True |
| NFL | 2025-26 | p_mono_xgb_tail | floor_0.80 | 312 | 80 | 0.8750 | 0.8337 | 0.5457 | 55.47 | 44.03 | 65.91 | 10.30 | True |
| NFL | 2025-26 | p_xgb_count | floor_0.70 | 3,648 | 195 | 0.6151 | 0.7836 | 0.5477 | 8.89 | 3.59 | 13.93 | 3.19 | True |
| NFL | 2025-26 | p_xgb_count | floor_0.75 | 2,212 | 193 | 0.6356 | 0.8230 | 0.5506 | 11.95 | 5.29 | 19.10 | 3.39 | True |
| NFL | 2025-26 | p_xgb_count | floor_0.75_NO | 630 | 153 | 0.7683 | 0.8307 | 0.5592 | 33.35 | 24.53 | 42.34 | 7.10 | True |
| NFL | 2025-26 | p_xgb_count | floor_0.80 | 1,212 | 178 | 0.6757 | 0.8638 | 0.5541 | 18.31 | 9.61 | 26.48 | 4.14 | True |
| NFL | 2025-26 | p_xgb_count | floor_0.85 | 621 | 142 | 0.7021 | 0.9033 | 0.5569 | 22.33 | 10.04 | 34.47 | 3.52 | True |
| NFL | 2025-26 | p_xgb_count | floor_0.85_NO | 203 | 82 | 0.8030 | 0.9167 | 0.5659 | 37.79 | 19.96 | 53.95 | 4.04 | True |
| NFL | 2025-26 | p_xgb_count | floor_0.90 | 293 | 98 | 0.7338 | 0.9367 | 0.5577 | 27.69 | 11.62 | 43.16 | 3.39 | True |
| NFL | 2024-25 | p_xgb_resid | floor_0.75 | 1,234 | 190 | 0.7601 | 0.8078 | 0.6802 | 9.48 | 4.15 | 14.69 | 3.56 | True |
| NFL | 2024-25 | p_xgb_resid | floor_0.75_NO | 1,037 | 183 | 0.7686 | 0.8121 | 0.6670 | 12.81 | 6.62 | 18.92 | 4.16 | True |
| NFL | 2024-25 | p_xgb_resid | floor_0.80 | 605 | 151 | 0.8347 | 0.8439 | 0.6562 | 24.44 | 16.86 | 31.79 | 6.36 | True |
| NFL | 2024-25 | p_xgb_resid | floor_0.85 | 239 | 75 | 0.8745 | 0.8771 | 0.6280 | 35.94 | 22.69 | 47.28 | 5.69 | True |
| NFL | 2024-25 | p_xgb_resid | floor_0.85_NO | 236 | 73 | 0.8729 | 0.8772 | 0.6263 | 36.03 | 21.59 | 48.43 | 5.62 | True |
| NFL | 2025-26 | p_xgb_resid | edge_ev_gt_0.02 | 4,830 | 195 | 0.6182 | 0.6396 | 0.5322 | 12.52 | 8.11 | 16.88 | 5.63 | True |
| NFL | 2025-26 | p_xgb_resid | edge_ev_gt_0.04 | 3,288 | 194 | 0.6420 | 0.6678 | 0.5319 | 16.91 | 11.70 | 21.88 | 6.30 | True |
| NFL | 2025-26 | p_xgb_resid | edge_ev_gt_0.06 | 2,306 | 192 | 0.6895 | 0.6975 | 0.5321 | 25.53 | 19.86 | 31.55 | 8.12 | True |
| NFL | 2025-26 | p_xgb_resid | floor_0.70 | 1,121 | 168 | 0.7788 | 0.7789 | 0.5684 | 33.09 | 26.02 | 40.01 | 9.05 | True |
| NFL | 2025-26 | p_xgb_resid | floor_0.75 | 696 | 137 | 0.8089 | 0.8121 | 0.5687 | 38.17 | 29.33 | 46.54 | 8.87 | True |
| NFL | 2025-26 | p_xgb_resid | floor_0.75_NO | 682 | 134 | 0.8065 | 0.8129 | 0.5664 | 38.29 | 30.13 | 47.36 | 8.80 | True |
| NFL | 2025-26 | p_xgb_resid | floor_0.80 | 371 | 93 | 0.8598 | 0.8466 | 0.5657 | 47.60 | 36.23 | 57.81 | 8.39 | True |
| NFL | 2025-26 | p_xgb_resid | floor_0.85 | 144 | 45 | 0.9375 | 0.8849 | 0.5615 | 62.09 | 47.80 | 72.80 | 9.16 | True |
| NFL | 2025-26 | p_xgb_resid | floor_0.85_NO | 144 | 45 | 0.9375 | 0.8849 | 0.5615 | 62.09 | 47.80 | 72.80 | 9.16 | True |
| NFL | 2024-25 | p_xgb_tail | floor_0.70 | 1,705 | 189 | 0.7284 | 0.7711 | 0.6403 | 11.18 | 5.66 | 16.42 | 4.13 | True |
| NFL | 2024-25 | p_xgb_tail | floor_0.75 | 956 | 171 | 0.7730 | 0.8093 | 0.6243 | 20.87 | 13.35 | 28.23 | 5.65 | True |
| NFL | 2024-25 | p_xgb_tail | floor_0.75_NO | 917 | 164 | 0.7699 | 0.8110 | 0.6213 | 20.95 | 13.61 | 28.88 | 5.41 | True |
| NFL | 2024-25 | p_xgb_tail | floor_0.80 | 487 | 112 | 0.8665 | 0.8448 | 0.6011 | 40.48 | 30.41 | 49.30 | 8.15 | True |
| NFL | 2024-25 | p_xgb_tail | floor_0.85 | 209 | 61 | 0.8804 | 0.8743 | 0.6072 | 41.33 | 26.03 | 53.30 | 5.89 | True |
| NFL | 2024-25 | p_xgb_tail | floor_0.85_NO | 209 | 61 | 0.8804 | 0.8743 | 0.6072 | 41.33 | 26.03 | 53.30 | 5.89 | True |
| NFL | 2025-26 | p_xgb_tail | edge_ev_gt_0.02 | 5,610 | 195 | 0.5932 | 0.6276 | 0.5189 | 10.63 | 6.74 | 14.53 | 5.24 | True |
| NFL | 2025-26 | p_xgb_tail | edge_ev_gt_0.04 | 3,990 | 195 | 0.6170 | 0.6497 | 0.5160 | 15.71 | 11.03 | 20.47 | 6.36 | True |
| NFL | 2025-26 | p_xgb_tail | edge_ev_gt_0.06 | 2,830 | 194 | 0.6481 | 0.6749 | 0.5137 | 22.05 | 15.92 | 27.89 | 7.54 | True |
| NFL | 2025-26 | p_xgb_tail | floor_0.70 | 1,119 | 159 | 0.7730 | 0.7739 | 0.5504 | 36.24 | 29.41 | 43.49 | 9.97 | True |
| NFL | 2025-26 | p_xgb_tail | floor_0.75 | 652 | 121 | 0.7929 | 0.8103 | 0.5477 | 40.40 | 31.33 | 49.71 | 8.04 | True |
| NFL | 2025-26 | p_xgb_tail | floor_0.75_NO | 645 | 120 | 0.7938 | 0.8108 | 0.5473 | 40.65 | 30.03 | 49.97 | 7.96 | True |
| NFL | 2025-26 | p_xgb_tail | floor_0.80 | 332 | 77 | 0.8313 | 0.8447 | 0.5461 | 47.60 | 32.45 | 60.18 | 6.92 | True |
| NFL | 2025-26 | p_xgb_tail | floor_0.85 | 120 | 32 | 0.9583 | 0.8813 | 0.5493 | 69.19 | 56.43 | 78.66 | 12.43 | True |
| NFL | 2025-26 | p_xgb_tail | floor_0.85_NO | 120 | 32 | 0.9583 | 0.8813 | 0.5493 | 69.19 | 56.43 | 78.66 | 12.43 | True |

## 6. MLB (CLA-086 walk-forward legs, 2022-2025; no prices, calibration only)

| test_season | train_seasons | gid_overlap | predictor | n | n_test_games | hit | mean_p | brier | logloss | ece10 | brier_diff_vs_ref | brier_diff_lo | brier_diff_hi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2023 | 2022 | 0 | p0 | 42,570 | 2365 | 0.8929 | 0.9012 | 0.0934 | 0.3290 | 0.0083 | 0.0000 | 0.0000 | 0.0000 |
| 2023 | 2022 | 0 | p1 | 42,570 | 2365 | 0.8929 | 0.8995 | 0.0926 | 0.3252 | 0.0066 | -0.0008 | -0.0011 | -0.0005 |
| 2023 | 2022 | 0 | platt_p0 | 42,570 | 2365 | 0.8929 | 0.9117 | 0.0938 | 0.3308 | 0.0188 | 0.0003 | 0.0002 | 0.0005 |
| 2023 | 2022 | 0 | platt_p1 | 42,570 | 2365 | 0.8929 | 0.9085 | 0.0928 | 0.3263 | 0.0156 | -0.0006 | -0.0009 | -0.0004 |
| 2024 | 2022+2023 | 0 | p0 | 42,246 | 2347 | 0.9007 | 0.8981 | 0.0876 | 0.3131 | 0.0025 | 0.0000 | 0.0000 | 0.0000 |
| 2024 | 2022+2023 | 0 | p1 | 42,246 | 2347 | 0.9007 | 0.9012 | 0.0870 | 0.3106 | 0.0012 | -0.0005 | -0.0008 | -0.0003 |
| 2024 | 2022+2023 | 0 | platt_p0 | 42,246 | 2347 | 0.9007 | 0.8994 | 0.0875 | 0.3130 | 0.0017 | -0.0000 | -0.0000 | 0.0000 |
| 2024 | 2022+2023 | 0 | platt_p1 | 42,246 | 2347 | 0.9007 | 0.9024 | 0.0870 | 0.3107 | 0.0029 | -0.0005 | -0.0008 | -0.0003 |
| 2025 | 2022+2023+2024 | 0 | p0 | 29,754 | 1653 | 0.9010 | 0.8988 | 0.0874 | 0.3129 | 0.0022 | 0.0000 | 0.0000 | 0.0000 |
| 2025 | 2022+2023+2024 | 0 | p1 | 29,754 | 1653 | 0.9010 | 0.9003 | 0.0865 | 0.3090 | 0.0027 | -0.0008 | -0.0012 | -0.0004 |
| 2025 | 2022+2023+2024 | 0 | platt_p0 | 29,754 | 1653 | 0.9010 | 0.9005 | 0.0874 | 0.3128 | 0.0005 | -0.0000 | -0.0000 | 0.0000 |
| 2025 | 2022+2023+2024 | 0 | platt_p1 | 29,754 | 1653 | 0.9010 | 0.9009 | 0.0865 | 0.3090 | 0.0030 | -0.0008 | -0.0013 | -0.0004 |

| test_season | predictor | rule | n | n_games | hit | hit_lo | hit_hi | mean_p |
|---|---|---|---|---|---|---|---|---|
| 2023 | p0 | floor_0.90 | 26,015 | 2365 | 0.9258 | 0.9189 | 0.9322 | 0.9315 |
| 2023 | p0 | floor_0.95 | 4,730 | 2365 | 0.9567 | 0.9505 | 0.9628 | 0.9599 |
| 2023 | p1 | floor_0.90 | 24,518 | 2365 | 0.9317 | 0.9249 | 0.9381 | 0.9346 |
| 2023 | p1 | floor_0.95 | 6,454 | 2365 | 0.9585 | 0.9518 | 0.9649 | 0.9590 |
| 2024 | p0 | floor_0.90 | 23,470 | 2347 | 0.9329 | 0.9271 | 0.9387 | 0.9325 |
| 2024 | p0 | floor_0.95 | 4,694 | 2347 | 0.9572 | 0.9512 | 0.9631 | 0.9587 |
| 2024 | p1 | floor_0.90 | 25,152 | 2347 | 0.9336 | 0.9273 | 0.9396 | 0.9345 |
| 2024 | p1 | floor_0.95 | 7,120 | 2347 | 0.9587 | 0.9524 | 0.9644 | 0.9585 |
| 2025 | p0 | floor_0.90 | 14,877 | 1653 | 0.9378 | 0.9305 | 0.9449 | 0.9365 |
| 2025 | p0 | floor_0.95 | 3,306 | 1653 | 0.9519 | 0.9440 | 0.9589 | 0.9583 |
| 2025 | p1 | floor_0.90 | 16,120 | 1653 | 0.9385 | 0.9314 | 0.9455 | 0.9373 |
| 2025 | p1 | floor_0.95 | 4,852 | 1653 | 0.9604 | 0.9530 | 0.9673 | 0.9590 |

## 7. NCAAF (CLA-083 OOF right-tail legs, 2026-11-24..2026-12-26 only — single season, secondary; no posted prop prices)

| predictor | slice | n | n_clusters | hit | mean_p | brier | logloss | ece10 | brier_diff_vs_ref | brier_diff_lo | brier_diff_hi |
|---|---|---|---|---|---|---|---|---|---|---|---|
| p0 | all | 11,938 | 102 | 0.3087 | 0.3071 | 0.1499 | 0.4571 | 0.0084 | 0.0000 | 0.0000 | 0.0000 |
| p0 | mk=rec | 4,284 | 101 | 0.3581 | 0.3485 | 0.1525 | 0.4645 | 0.0167 | 0.0000 | 0.0000 | 0.0000 |
| p0 | mk=recy | 4,998 | 101 | 0.2711 | 0.2606 | 0.1462 | 0.4461 | 0.0111 | 0.0000 | 0.0000 | 0.0000 |
| p0 | mk=ry | 2,656 | 102 | 0.2997 | 0.3280 | 0.1528 | 0.4660 | 0.0283 | 0.0000 | 0.0000 | 0.0000 |
| p0 | grp=ccg | 1,234 | 10 | 0.2893 | 0.3323 | 0.1605 | 0.4831 | 0.0430 | 0.0000 | 0.0000 | 0.0000 |
| p0 | grp=post | 2,668 | 23 | 0.3126 | 0.2958 | 0.1503 | 0.4554 | 0.0243 | 0.0000 | 0.0000 | 0.0000 |
| p0 | grp=reg | 8,036 | 69 | 0.3104 | 0.3070 | 0.1482 | 0.4537 | 0.0096 | 0.0000 | 0.0000 | 0.0000 |
| p1 | all | 11,938 | 102 | 0.3087 | 0.3093 | 0.1484 | 0.4531 | 0.0059 | -0.0015 | -0.0033 | -0.0000 |
| p1 | mk=rec | 4,284 | 101 | 0.3581 | 0.3512 | 0.1527 | 0.4648 | 0.0146 | 0.0002 | -0.0016 | 0.0019 |
| p1 | mk=recy | 4,998 | 101 | 0.2711 | 0.2649 | 0.1452 | 0.4431 | 0.0085 | -0.0010 | -0.0037 | 0.0014 |
| p1 | mk=ry | 2,656 | 102 | 0.2997 | 0.3253 | 0.1474 | 0.4528 | 0.0323 | -0.0054 | -0.0096 | -0.0016 |
| p1 | grp=ccg | 1,234 | 10 | 0.2893 | 0.3266 | 0.1573 | 0.4746 | 0.0423 | -0.0032 | -0.0077 | 0.0013 |
| p1 | grp=post | 2,668 | 23 | 0.3126 | 0.2992 | 0.1504 | 0.4557 | 0.0190 | 0.0001 | -0.0031 | 0.0032 |
| p1 | grp=reg | 8,036 | 69 | 0.3104 | 0.3100 | 0.1464 | 0.4489 | 0.0095 | -0.0018 | -0.0042 | 0.0001 |

| predictor | rule | n | hit | hit_lo | hit_hi | mean_p |
|---|---|---|---|---|---|---|
| p0 | p_ge_0.50 | 2,808 | 0.6884 | 0.6624 | 0.7145 | 0.6812 |
| p0 | p_ge_0.60 | 1,909 | 0.7438 | 0.7159 | 0.7709 | 0.7410 |
| p0 | p_ge_0.70 | 1,146 | 0.8072 | 0.7765 | 0.8368 | 0.8007 |
| p0 | p_ge_0.80 | 513 | 0.8850 | 0.8513 | 0.9156 | 0.8621 |
| p0 | p_ge_0.90 | 120 | 0.9417 | 0.8983 | 0.9760 | 0.9235 |
| p1 | p_ge_0.50 | 2,868 | 0.6890 | 0.6633 | 0.7134 | 0.6848 |
| p1 | p_ge_0.60 | 2,012 | 0.7445 | 0.7158 | 0.7717 | 0.7424 |
| p1 | p_ge_0.70 | 1,238 | 0.8069 | 0.7799 | 0.8352 | 0.8019 |
| p1 | p_ge_0.80 | 578 | 0.8789 | 0.8489 | 0.9074 | 0.8650 |
| p1 | p_ge_0.90 | 134 | 0.9478 | 0.9091 | 0.9841 | 0.9262 |

## 8. Secondary sanity check: 2026-27 forward legs (Nov-Dec 2026), calibrators trained on all historical seasons

| sport | predictor | n_forward_rows_total | n_forward_rows_priced | n | hit | mean_p | brier | logloss | ece10 | brier_diff_vs_ref | brier_diff_lo | brier_diff_hi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | fair | 7280 | 7230 | 7,230 | 0.8210 | 0.8337 | 0.1399 | 0.4486 | 0.0151 | 0.0000 | 0.0000 | 0.0000 |
| NBA | ask | 7280 | 7230 | 7,230 | 0.8210 | 0.8337 | 0.1399 | 0.4486 | 0.0151 | 0.0000 | 0.0000 | 0.0000 |
| NBA | platt_fair | 7280 | 7230 | 7,230 | 0.8210 | 0.8227 | 0.1398 | 0.4472 | 0.0118 | -0.0002 | -0.0004 | 0.0000 |
| NBA | platt_ask | 7280 | 7230 | 7,230 | 0.8210 | 0.8204 | 0.1398 | 0.4474 | 0.0155 | -0.0001 | -0.0004 | 0.0001 |
| NBA | iso_fair | 7280 | 7230 | 7,230 | 0.8210 | 0.8294 | 0.1398 | 0.4466 | 0.0087 | -0.0001 | -0.0003 | 0.0000 |
| NBA | f_p_model | 7280 | 7230 | 7,146 | 0.8196 | 0.8282 | 0.1398 | 0.4446 | 0.0087 | -0.0011 | -0.0020 | -0.0003 |
| NHL | fair | 1483 | 990 | 990 | 0.8424 | 0.8384 | 0.1232 | 0.4040 | 0.0282 | 0.0000 | 0.0000 | 0.0000 |
| NHL | ask | 1483 | 990 | 990 | 0.8424 | 0.8384 | 0.1232 | 0.4040 | 0.0282 | 0.0000 | 0.0000 | 0.0000 |
| NHL | platt_fair | 1483 | 990 | 990 | 0.8424 | 0.8476 | 0.1232 | 0.4039 | 0.0204 | 0.0000 | -0.0005 | 0.0006 |
| NHL | platt_ask | 1483 | 990 | 990 | 0.8424 | 0.8089 | 0.1243 | 0.4081 | 0.0402 | 0.0011 | -0.0008 | 0.0028 |
| NHL | iso_fair | 1483 | 990 | 990 | 0.8424 | 0.8704 | 0.1248 | 0.5126 | 0.0390 | 0.0016 | -0.0003 | 0.0037 |
| NHL | f_p_model | 1483 | 990 | 844 | 0.8412 | 0.8376 | 0.1267 | 0.4131 | 0.0207 | 0.0009 | -0.0011 | 0.0031 |
| NCAAB | fair | 51051 | 51051 | 51,051 | 0.7489 | 0.7630 | 0.1556 | 0.4802 | 0.0153 | 0.0000 | 0.0000 | 0.0000 |
| NCAAB | ask | 51051 | 51051 | 51,051 | 0.7489 | 0.7630 | 0.1556 | 0.4802 | 0.0153 | 0.0000 | 0.0000 | 0.0000 |
| NCAAB | platt_fair | 51051 | 51051 | 51,051 | 0.7489 | 0.7767 | 0.1563 | 0.4854 | 0.0302 | 0.0007 | 0.0005 | 0.0009 |
| NCAAB | platt_ask | 51051 | 51051 | 51,051 | 0.7489 | 0.7567 | 0.1558 | 0.4820 | 0.0208 | 0.0002 | 0.0000 | 0.0005 |
| NCAAB | iso_fair | 51051 | 51051 | 51,051 | 0.7489 | 0.7769 | 0.1565 | 0.5390 | 0.0290 | 0.0009 | 0.0007 | 0.0011 |
| NCAAB | f_p_model | 51051 | 51051 | 51,051 | 0.7489 | 0.7592 | 0.1684 | 0.5095 | 0.0103 | 0.0129 | 0.0106 | 0.0152 |

## 9. Kalshi combos: leg calibration, ticket joint vs independence, RFQ fill haircut

Leg-level calibration (settled hit/miss legs inside graded combo tickets):

| predictor | slice | n | n_clusters | hit | mean_p | brier | logloss | ece10 | calib_slope |
|---|---|---|---|---|---|---|---|---|---|
| side_ask | all | 13,815 | 413 | 0.8504 | 0.8608 | 0.1196 | 0.3942 | 0.0133 | 0.9555 |
| side_ask | sport=NBA | 8,260 | 350 | 0.8621 | 0.8704 | 0.1117 | 0.3736 | 0.0112 | 0.9765 |
| side_ask | sport=NCAAB | 1,239 | 115 | 0.8345 | 0.8622 | 0.1324 | 0.4305 | 0.0280 | 0.8854 |
| side_ask | sport=NCAAF | 64 | 10 | 0.8125 | 0.8477 | 0.1562 | 0.4926 | 0.1080 | 0.4444 |
| side_ask | sport=NFL | 1,406 | 122 | 0.7881 | 0.8194 | 0.1567 | 0.4837 | 0.0374 | 0.8475 |
| side_ask | sport=NHL | 2,846 | 199 | 0.8549 | 0.8531 | 0.1178 | 0.3918 | 0.0177 | 0.9768 |
| side_ask | side=no | 7,731 | 298 | 0.8653 | 0.8711 | 0.1111 | 0.3738 | 0.0073 | 1.0058 |
| side_ask | side=yes | 6,084 | 368 | 0.8314 | 0.8476 | 0.1305 | 0.4203 | 0.0221 | 0.9006 |
| model_p | all | 8,460 | 286 | 0.8567 | 0.8595 | 0.1187 | 0.3948 | 0.0220 | 0.7856 |
| model_p | sport=NBA | 5,437 | 233 | 0.8652 | 0.8630 | 0.1134 | 0.3810 | 0.0150 | 0.7843 |
| model_p | sport=NCAAB | 785 | 69 | 0.8408 | 0.8802 | 0.1318 | 0.4339 | 0.0506 | 0.6948 |
| model_p | sport=NCAAF | 40 | 3 | 0.8750 | 0.8602 | 0.1107 | 0.3749 | 0.0442 | n/a |
| model_p | sport=NFL | 656 | 59 | 0.8445 | 0.8005 | 0.1248 | 0.4108 | 0.0705 | 0.8622 |
| model_p | sport=NHL | 1,542 | 121 | 0.8398 | 0.8620 | 0.1283 | 0.4169 | 0.0300 | 1.0058 |
| model_p | side=no | 4,984 | 217 | 0.8720 | 0.8706 | 0.1097 | 0.3726 | 0.0230 | 0.7530 |
| model_p | side=yes | 3,476 | 254 | 0.8349 | 0.8437 | 0.1316 | 0.4266 | 0.0210 | 0.7743 |
| cal_p | all | 1,863 | 71 | 0.8068 | 0.8087 | 0.1449 | 0.4573 | 0.0394 | 1.2303 |
| cal_p | sport=NBA | 605 | 48 | 0.7702 | 0.8082 | 0.1563 | 0.4743 | 0.1048 | 1.5149 |
| cal_p | sport=NCAAB | 723 | 56 | 0.8313 | 0.8219 | 0.1378 | 0.4466 | 0.0355 | 0.6884 |
| cal_p | sport=NHL | 535 | 48 | 0.8150 | 0.7914 | 0.1418 | 0.4525 | 0.0327 | 1.3784 |
| cal_p | side=no | 1,021 | 57 | 0.8521 | 0.8175 | 0.1193 | 0.3961 | 0.0404 | 1.7190 |
| cal_p | side=yes | 842 | 71 | 0.7518 | 0.7980 | 0.1761 | 0.5315 | 0.0762 | 0.9478 |
| placement_p_alt | all | 241 | 7 | 0.8755 | 0.7987 | 0.1118 | 0.3810 | 0.0833 | 1.0328 |
| placement_p_alt | sport=NBA | 163 | 6 | 0.8896 | 0.7882 | 0.1019 | 0.3551 | 0.1110 | 1.4467 |
| placement_p_alt | sport=NFL | 10 | 2 | 1.0000 | 0.8525 | 0.0225 | 0.1601 | 0.1475 | n/a |
| placement_p_alt | sport=NHL | 68 | 3 | 0.8235 | 0.8160 | 0.1486 | 0.4754 | 0.0910 | -0.5894 |
| placement_p_alt | side=no | 73 | 3 | 0.7945 | 0.8154 | 0.1670 | 0.5194 | 0.1126 | -0.7624 |
| placement_p_alt | side=yes | 168 | 6 | 0.9107 | 0.7915 | 0.0878 | 0.3208 | 0.1286 | 1.9040 |

| predictor | bin_lo | bin_hi | n | mean_p | hit | hit_lo | hit_hi |
|---|---|---|---|---|---|---|---|
| side_ask | 0.0000 | 0.5000 | 47 | 0.3687 | 0.4043 | 0.2683 | 0.5208 |
| side_ask | 0.5000 | 0.6000 | 212 | 0.5540 | 0.6226 | 0.5698 | 0.6789 |
| side_ask | 0.6000 | 0.7000 | 427 | 0.6488 | 0.6581 | 0.6171 | 0.7006 |
| side_ask | 0.7000 | 0.7500 | 540 | 0.7224 | 0.6833 | 0.6442 | 0.7211 |
| side_ask | 0.7500 | 0.8000 | 1,134 | 0.7717 | 0.7346 | 0.7130 | 0.7581 |
| side_ask | 0.8000 | 0.8500 | 2,074 | 0.8211 | 0.8009 | 0.7840 | 0.8183 |
| side_ask | 0.8500 | 0.9000 | 3,638 | 0.8713 | 0.8716 | 0.8614 | 0.8822 |
| side_ask | 0.9000 | 0.9500 | 4,515 | 0.9208 | 0.9076 | 0.9006 | 0.9156 |
| side_ask | 0.9500 | 1.0000 | 1,228 | 0.9646 | 0.9642 | 0.9539 | 0.9744 |
| model_p | 0.0000 | 0.5000 | 46 | 0.4054 | 0.5000 | 0.3721 | 0.6471 |
| model_p | 0.5000 | 0.6000 | 88 | 0.5583 | 0.6250 | 0.5211 | 0.7400 |
| model_p | 0.6000 | 0.7000 | 190 | 0.6513 | 0.6632 | 0.5949 | 0.7258 |
| model_p | 0.7000 | 0.7500 | 213 | 0.7289 | 0.7183 | 0.6591 | 0.7647 |
| model_p | 0.7500 | 0.8000 | 1,103 | 0.7742 | 0.8386 | 0.8071 | 0.8661 |
| model_p | 0.8000 | 0.8500 | 1,417 | 0.8260 | 0.8045 | 0.7801 | 0.8297 |
| model_p | 0.8500 | 0.9000 | 2,499 | 0.8762 | 0.8587 | 0.8441 | 0.8724 |
| model_p | 0.9000 | 0.9500 | 2,222 | 0.9237 | 0.9140 | 0.9027 | 0.9255 |
| model_p | 0.9500 | 1.0000 | 682 | 0.9656 | 0.9516 | 0.9313 | 0.9637 |

Ticket-level: realized win rate vs mean independence product of leg side_ask / model_p:

| slice | n_tickets | wins | win_rate | n_with_side_ask | mean_indep_prod_side_ask | realized_over_indep_side_ask | n_with_model_p | mean_indep_prod_model_p | realized_over_indep_model_p | mean_legs |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 527 | 10 | 0.0190 | 383.0000 | 0.0368 | 0.4971 | 234.0000 | 0.0572 | 0.2990 | 31.2429 |
| legs=(0, 5] | 14 | 2 | 0.1429 | 11.0000 | 0.2355 | 0.7721 | 7.0000 | 0.3762 | 0.3797 | 3.6429 |
| legs=(10, 15] | 83 | 0 | 0.0000 | 40.0000 | 0.0451 | 0.0000 | 21.0000 | 0.0960 | 0.0000 | 13.0000 |
| legs=(15, 20] | 64 | 1 | 0.0156 | 45.0000 | 0.0431 | 0.5154 | 26.0000 | 0.0616 | 0.0000 | 17.8906 |
| legs=(20, 30] | 89 | 4 | 0.0449 | 62.0000 | 0.0221 | 1.4600 | 47.0000 | 0.0234 | 1.8148 | 25.0899 |
| legs=(30, 50] | 163 | 1 | 0.0061 | 140.0000 | 0.0116 | 0.0000 | 73.0000 | 0.0146 | 0.0000 | 38.8834 |
| legs=(5, 10] | 36 | 2 | 0.0556 | 19.0000 | 0.2431 | 0.4330 | 17.0000 | 0.2862 | 0.2055 | 8.8056 |
| legs=(50, 200] | 78 | 0 | 0.0000 | 66.0000 | 0.0021 | 0.0000 | 43.0000 | 0.0022 | 0.0000 | 67.9744 |
| sports=NBA | 124 | 4 | 0.0323 | 111.0000 | 0.0517 | 0.3483 | 73.0000 | 0.0775 | 0.1767 | 33.1210 |
| sports=NBA+NCAAB | 20 | 0 | 0.0000 | 18.0000 | 0.0688 | 0.0000 | 15.0000 | 0.0975 | 0.0000 | 30.1500 |
| sports=NBA+NCAAB+NFL+NHL | 15 | 0 | 0.0000 | 11.0000 | 0.0050 | 0.0000 | n/a | n/a | n/a | 44.6667 |
| sports=NBA+NCAAB+NHL | 61 | 1 | 0.0164 | 55.0000 | 0.0227 | 0.8010 | 26.0000 | 0.0213 | 0.0000 | 36.4754 |
| sports=NBA+NFL | 43 | 0 | 0.0000 | 33.0000 | 0.0047 | 0.0000 | 15.0000 | 0.0062 | 0.0000 | 36.0233 |
| sports=NBA+NFL+NHL | 44 | 1 | 0.0227 | 35.0000 | 0.0155 | 1.8405 | 19.0000 | 0.0288 | 0.0000 | 41.7727 |
| sports=NBA+NHL | 63 | 1 | 0.0159 | 51.0000 | 0.0224 | 0.0000 | 37.0000 | 0.0331 | 0.0000 | 31.1429 |
| sports=NCAAB+NHL | 18 | 0 | 0.0000 | 18.0000 | 0.0049 | 0.0000 | 18.0000 | 0.0144 | 0.0000 | 32.2778 |
| sports=NCAAF | 15 | 0 | 0.0000 | n/a | n/a | n/a | n/a | n/a | n/a | 19.6000 |
| sports=NFL | 67 | 2 | 0.0299 | 25.0000 | 0.0439 | 1.8210 | 13.0000 | 0.0606 | 2.5389 | 17.6119 |
| sports=NHL | 16 | 1 | 0.0625 | 7.0000 | 0.1727 | 0.8273 | 6.0000 | 0.2007 | 0.8306 | 32.5625 |
| builder_floor=0.50 | 1 | 0 | 0.0000 | 1.0000 | 0.0034 | 0.0000 | 1.0000 | 0.0106 | 0.0000 | 22.0000 |
| builder_floor=0.65 | 2 | 0 | 0.0000 | 2.0000 | 0.0002 | 0.0000 | 2.0000 | 0.0010 | 0.0000 | 34.5000 |
| builder_floor=0.67 | 1 | 0 | 0.0000 | 1.0000 | 0.0052 | 0.0000 | 1.0000 | 0.0173 | 0.0000 | 22.0000 |
| builder_floor=0.68 | 4 | 0 | 0.0000 | 4.0000 | 0.0031 | 0.0000 | 4.0000 | 0.0036 | 0.0000 | 36.2500 |
| builder_floor=0.70 | 16 | 0 | 0.0000 | 16.0000 | 0.0042 | 0.0000 | 11.0000 | 0.0120 | 0.0000 | 27.5000 |
| builder_floor=0.75 | 25 | 0 | 0.0000 | 25.0000 | 0.0056 | 0.0000 | 25.0000 | 0.0179 | 0.0000 | 30.3600 |
| builder_floor=0.80 | 60 | 0 | 0.0000 | 59.0000 | 0.0422 | 0.0000 | 32.0000 | 0.1028 | 0.0000 | 42.4833 |
| builder_floor=0.82 | 1 | 0 | 0.0000 | 1.0000 | 0.0035 | 0.0000 | n/a | n/a | n/a | 48.0000 |
| builder_floor=0.83 | 3 | 0 | 0.0000 | 3.0000 | 0.0692 | 0.0000 | 3.0000 | 0.0214 | 0.0000 | 42.3333 |
| builder_floor=0.85 | 17 | 0 | 0.0000 | 17.0000 | 0.0095 | 0.0000 | 12.0000 | 0.0285 | 0.0000 | 44.8235 |
| builder_floor=0.86 | 1 | 0 | 0.0000 | 1.0000 | 0.0012 | 0.0000 | 1.0000 | 0.0007 | 0.0000 | 67.0000 |
| builder_floor=0.87 | 10 | 0 | 0.0000 | 10.0000 | 0.0205 | 0.0000 | 2.0000 | 0.1791 | 0.0000 | 63.6000 |
| builder_floor=0.89 | 1 | 0 | 0.0000 | 1.0000 | 0.0037 | 0.0000 | 1.0000 | 0.0053 | 0.0000 | 65.0000 |
| builder_floor=0.90 | 2 | 0 | 0.0000 | 2.0000 | 0.0367 | 0.0000 | 1.0000 | 0.0885 | 0.0000 | 92.0000 |
| builder_floor=none | 383 | 10 | 0.0261 | 240.0000 | 0.0446 | 0.6536 | 138.0000 | 0.0624 | 0.4647 | 27.5979 |
| all_legs_model_p_ge_0.70 | 190 | 4 | 0.0211 | 190.0000 | 0.0541 | 0.3889 | 190.0000 | 0.0673 | 0.3127 | 36.4684 |
| all_legs_side_ask_ge_0.70 | 267 | 6 | 0.0225 | 267.0000 | 0.0482 | 0.4661 | 167.0000 | 0.0745 | 0.3215 | 40.1423 |
| all_legs_model_p_ge_0.75 | 168 | 4 | 0.0238 | 168.0000 | 0.0606 | 0.3926 | 168.0000 | 0.0750 | 0.3176 | 37.6726 |
| all_legs_side_ask_ge_0.75 | 212 | 6 | 0.0283 | 212.0000 | 0.0559 | 0.5065 | 132.0000 | 0.0800 | 0.3787 | 42.6321 |
| all_legs_model_p_ge_0.80 | 96 | 1 | 0.0104 | 96.0000 | 0.0829 | 0.1257 | 96.0000 | 0.1111 | 0.0937 | 37.8854 |
| all_legs_side_ask_ge_0.80 | 150 | 5 | 0.0333 | 150.0000 | 0.0687 | 0.4855 | 84.0000 | 0.1121 | 0.3186 | 43.3933 |
| all_legs_model_p_ge_0.85 | 49 | 1 | 0.0204 | 49.0000 | 0.1367 | 0.1493 | 49.0000 | 0.1912 | 0.1067 | 33.7959 |
| all_legs_side_ask_ge_0.85 | 65 | 2 | 0.0308 | 65.0000 | 0.0820 | 0.3752 | 32.0000 | 0.1505 | 0.2077 | 48.2308 |
| all_legs_model_p_ge_0.90 | 7 | 0 | 0.0000 | 7.0000 | 0.3604 | 0.0000 | 7.0000 | 0.4550 | 0.0000 | 19.2857 |
| all_legs_side_ask_ge_0.90 | 7 | 0 | 0.0000 | 7.0000 | 0.2982 | 0.0000 | 6.0000 | 0.3723 | 0.0000 | 44.1429 |

RFQ fill haircut = filled multiplier / posted multiplier (deduped placement rows with both values):

| slice | n | median_fill_ratio | mean_fill_ratio | p25_fill_ratio | p75_fill_ratio | share_below_0.60 | median_posted | median_filled | median_legs | slope | corr |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 247 | 0.6034 | 0.5996 | 0.4290 | 0.8186 | 0.4939 | 248.3950 | 124.6600 | 36.0000 | n/a | n/a |
| posted=[0.0, 50.0) | 38 | 0.8867 | 0.8372 | 0.7329 | 0.9581 | 0.0526 | 16.5313 | 14.1147 | 24.5000 | n/a | n/a |
| posted=[100.0, 250.0) | 49 | 0.6442 | 0.6822 | 0.5409 | 0.8159 | 0.4082 | 156.2400 | 99.2725 | 34.0000 | n/a | n/a |
| posted=[1000.0, 1000000000.0) | 62 | 0.3231 | 0.3333 | 0.1578 | 0.5001 | 0.9516 | 1864.3509 | 667.5973 | 41.0000 | n/a | n/a |
| posted=[250.0, 500.0) | 35 | 0.6474 | 0.6224 | 0.4400 | 0.7910 | 0.4000 | 355.8300 | 217.3900 | 46.0000 | n/a | n/a |
| posted=[50.0, 100.0) | 37 | 0.7060 | 0.7217 | 0.5982 | 0.8889 | 0.2703 | 71.5400 | 51.9800 | 35.0000 | n/a | n/a |
| posted=[500.0, 1000.0) | 26 | 0.5330 | 0.5274 | 0.4236 | 0.6556 | 0.6538 | 679.2247 | 366.7014 | 42.5000 | n/a | n/a |
| legs=(0, 10] | 7 | 0.8969 | 0.8906 | 0.8688 | 0.9430 | 0.0000 | 80.2200 | 62.3600 | 9.0000 | n/a | n/a |
| legs=(10, 20] | 42 | 0.6753 | 0.7161 | 0.5660 | 0.8978 | 0.3571 | 145.5512 | 96.9100 | 16.5000 | n/a | n/a |
| legs=(20, 30] | 39 | 0.5489 | 0.5904 | 0.4202 | 0.8246 | 0.5641 | 278.1100 | 116.8800 | 25.0000 | n/a | n/a |
| legs=(30, 50] | 103 | 0.6204 | 0.6078 | 0.4392 | 0.7584 | 0.4466 | 156.2400 | 93.5155 | 38.0000 | n/a | n/a |
| legs=(50, 200] | 56 | 0.4514 | 0.4673 | 0.2358 | 0.6546 | 0.6964 | 940.2447 | 407.1604 | 68.0000 | n/a | n/a |
| model_floor=0.50 | 1 | 0.9646 | 0.9646 | 0.9646 | 0.9646 | 0.0000 | 293.6400 | 283.2500 | 22.0000 | n/a | n/a |
| model_floor=0.56 | 1 | 0.1773 | 0.1773 | 0.1773 | 0.1773 | 1.0000 | 6589.0900 | 1168.2613 | 126.0000 | n/a | n/a |
| model_floor=0.65 | 2 | 0.1700 | 0.1700 | 0.1454 | 0.1947 | 1.0000 | 4894.5550 | 801.1150 | 34.5000 | n/a | n/a |
| model_floor=0.67 | 1 | 0.4851 | 0.4851 | 0.4851 | 0.4851 | 1.0000 | 192.7900 | 93.5200 | 22.0000 | n/a | n/a |
| model_floor=0.68 | 4 | 0.3655 | 0.4109 | 0.3350 | 0.4413 | 0.7500 | 675.4050 | 220.2550 | 30.0000 | n/a | n/a |
| model_floor=0.70 | 16 | 0.5294 | 0.5458 | 0.4020 | 0.6880 | 0.6250 | 608.4164 | 239.0048 | 28.0000 | n/a | n/a |
| model_floor=0.75 | 25 | 0.5866 | 0.5983 | 0.5172 | 0.7100 | 0.5600 | 225.7900 | 116.8800 | 27.0000 | n/a | n/a |
| model_floor=0.80 | 68 | 0.6874 | 0.6636 | 0.4964 | 0.8618 | 0.3529 | 168.9050 | 96.4499 | 39.5000 | n/a | n/a |
| model_floor=0.82 | 1 | 0.7381 | 0.7381 | 0.7381 | 0.7381 | 0.0000 | 301.5455 | 222.5761 | 49.0000 | n/a | n/a |
| model_floor=0.83 | 2 | 0.7756 | 0.7756 | 0.7524 | 0.7988 | 0.0000 | 10.5196 | 8.0239 | 33.5000 | n/a | n/a |
| model_floor=0.85 | 20 | 0.4428 | 0.4910 | 0.4013 | 0.6196 | 0.7500 | 117.5415 | 85.0214 | 39.0000 | n/a | n/a |
| model_floor=0.86 | 1 | 0.5341 | 0.5341 | 0.5341 | 0.5341 | 1.0000 | 972.2200 | 519.2647 | 68.0000 | n/a | n/a |
| model_floor=0.87 | 12 | 0.4480 | 0.4991 | 0.2499 | 0.6300 | 0.7500 | 1374.6893 | 479.6436 | 76.0000 | n/a | n/a |
| model_floor=0.90 | 3 | 0.5216 | 0.4946 | 0.2656 | 0.7372 | 0.6667 | 64.1171 | 33.4435 | 50.0000 | n/a | n/a |
| model_floor=none | 90 | 0.6362 | 0.6173 | 0.4431 | 0.8488 | 0.4444 | 274.6437 | 148.5529 | 33.5000 | n/a | n/a |
| target=10 | 3 | 1.0361 | 1.0016 | 0.9673 | 1.0531 | 0.0000 | 10.7901 | 9.6959 | 18.0000 | n/a | n/a |
| target=10.18 | 1 | 0.9527 | 0.9527 | 0.9527 | 0.9527 | 0.0000 | 10.1777 | 9.6963 | 27.0000 | n/a | n/a |
| target=100 | 29 | 0.7162 | 0.6928 | 0.5101 | 0.8813 | 0.3103 | 150.7756 | 102.7593 | 36.0000 | n/a | n/a |
| target=1000 | 39 | 0.4310 | 0.3683 | 0.1707 | 0.5458 | 0.9487 | 1605.3000 | 519.2647 | 38.0000 | n/a | n/a |
| target=12 | 3 | 0.9609 | 0.9601 | 0.9473 | 0.9733 | 0.0000 | 13.5716 | 13.0410 | 19.0000 | n/a | n/a |
| target=14 | 1 | 0.9379 | 0.9379 | 0.9379 | 0.9379 | 0.0000 | 13.7149 | 12.8638 | 20.0000 | n/a | n/a |
| target=14.9 | 1 | 0.9542 | 0.9542 | 0.9542 | 0.9542 | 0.0000 | 14.9049 | 14.2216 | 23.0000 | n/a | n/a |
| target=15 | 2 | 0.9625 | 0.9625 | 0.9054 | 1.0195 | 0.0000 | 19.8326 | 19.4382 | 31.0000 | n/a | n/a |
| target=150 | 1 | 0.4846 | 0.4846 | 0.4846 | 0.4846 | 1.0000 | 175.4300 | 85.0219 | 46.0000 | n/a | n/a |
| target=1500 | 1 | 0.5774 | 0.5774 | 0.5774 | 0.5774 | 1.0000 | 852.0042 | 491.9420 | 70.0000 | n/a | n/a |
| target=16.2984 | 1 | 0.9594 | 0.9594 | 0.9594 | 0.9594 | 0.0000 | 16.2984 | 15.6374 | 25.0000 | n/a | n/a |
| target=160.57 | 1 | 0.5295 | 0.5295 | 0.5295 | 0.5295 | 1.0000 | 160.5700 | 85.0200 | 45.0000 | n/a | n/a |
| target=1650 | 1 | 0.0227 | 0.0227 | 0.0227 | 0.0227 | 1.0000 | 41195.9000 | 934.6323 | 111.0000 | n/a | n/a |
| target=17.15 | 1 | 0.9430 | 0.9430 | 0.9430 | 0.9430 | 0.0000 | 17.1522 | 16.1747 | 24.0000 | n/a | n/a |
| target=193.659 | 1 | 0.5126 | 0.5126 | 0.5126 | 0.5126 | 1.0000 | 193.6585 | 99.2725 | 45.0000 | n/a | n/a |
| target=198.9 | 1 | 0.1820 | 0.1820 | 0.1820 | 0.1820 | 1.0000 | 1092.8795 | 198.8943 | 72.0000 | n/a | n/a |
| target=2.3048 | 1 | 0.9769 | 0.9769 | 0.9769 | 0.9769 | 0.0000 | 2.3048 | 2.2516 | 10.0000 | n/a | n/a |
| target=20 | 1 | 0.7439 | 0.7439 | 0.7439 | 0.7439 | 0.0000 | 21.7413 | 16.1739 | 34.0000 | n/a | n/a |
| target=25 | 6 | 0.7406 | 0.7555 | 0.6770 | 0.8527 | 0.0000 | 36.5023 | 27.9641 | 33.5000 | n/a | n/a |
| target=250 | 32 | 0.6040 | 0.5852 | 0.4075 | 0.7894 | 0.4688 | 387.3589 | 219.9896 | 39.0000 | n/a | n/a |
| target=30 | 1 | 0.4430 | 0.4430 | 0.4430 | 0.4430 | 1.0000 | 31.6227 | 14.0093 | 35.0000 | n/a | n/a |
| target=300 | 1 | 0.0630 | 0.0630 | 0.0630 | 0.0630 | 1.0000 | 5118.4680 | 322.3244 | 37.0000 | n/a | n/a |
| target=325.69 | 1 | 0.4486 | 0.4486 | 0.4486 | 0.4486 | 1.0000 | 325.6900 | 146.0900 | 50.0000 | n/a | n/a |
| target=33.7293 | 1 | 0.8956 | 0.8956 | 0.8956 | 0.8956 | 0.0000 | 33.7293 | 30.2088 | 20.0000 | n/a | n/a |
| target=376.755 | 1 | 0.4270 | 0.4270 | 0.4270 | 0.4270 | 1.0000 | 376.7549 | 160.8579 | 50.0000 | n/a | n/a |
| target=4 | 1 | 0.9749 | 0.9749 | 0.9749 | 0.9749 | 0.0000 | 4.7857 | 4.6656 | 14.0000 | n/a | n/a |
| target=40 | 1 | 0.6155 | 0.6155 | 0.6155 | 0.6155 | 0.0000 | 42.2742 | 26.0210 | 33.0000 | n/a | n/a |
| target=44.19 | 1 | 0.6836 | 0.6836 | 0.6836 | 0.6836 | 0.0000 | 44.1900 | 30.2100 | 35.0000 | n/a | n/a |
| target=50 | 20 | 0.7359 | 0.7676 | 0.6532 | 0.8928 | 0.1000 | 76.6942 | 53.5050 | 33.0000 | n/a | n/a |
| target=50.2944 | 1 | 0.5982 | 0.5982 | 0.5982 | 0.5982 | 1.0000 | 50.2944 | 30.0879 | 35.0000 | n/a | n/a |
| target=500 | 42 | 0.4385 | 0.4716 | 0.3531 | 0.5811 | 0.7619 | 876.2934 | 415.6244 | 39.0000 | n/a | n/a |
| target=58.2133 | 1 | 1.1477 | 1.1477 | 1.1477 | 1.1477 | 0.0000 | 58.2133 | 66.8137 | 20.0000 | n/a | n/a |
| target=61.92 | 1 | 0.8889 | 0.8889 | 0.8889 | 0.8889 | 0.0000 | 61.9172 | 55.0365 | 32.0000 | n/a | n/a |
| target=64.12 | 1 | 0.5216 | 0.5216 | 0.5216 | 0.5216 | 1.0000 | 64.1171 | 33.4435 | 50.0000 | n/a | n/a |
| target=6421.35 | 1 | 0.3639 | 0.3639 | 0.3639 | 0.3639 | 1.0000 | 6421.3513 | 2336.4486 | 20.0000 | n/a | n/a |
| target=7.0714 | 1 | 1.0036 | 1.0036 | 1.0036 | 1.0036 | 0.0000 | 6.9088 | 6.9335 | 15.0000 | n/a | n/a |
| target=75 | 1 | 0.6442 | 0.6442 | 0.6442 | 0.6442 | 0.0000 | 159.4989 | 102.7525 | 46.0000 | n/a | n/a |
| target=750 | 3 | 0.7911 | 0.6368 | 0.4734 | 0.8773 | 0.3333 | 1385.5031 | 718.9417 | 55.0000 | n/a | n/a |
| target=8 | 1 | 0.8219 | 0.8219 | 0.8219 | 0.8219 | 0.0000 | 7.6053 | 6.2510 | 33.0000 | n/a | n/a |
| target=85 | 1 | 0.2345 | 0.2345 | 0.2345 | 0.2345 | 1.0000 | 362.5912 | 85.0206 | 67.0000 | n/a | n/a |
| target=98.39 | 1 | 0.8642 | 0.8642 | 0.8642 | 0.8642 | 0.0000 | 98.3854 | 85.0229 | 41.0000 | n/a | n/a |
| target=98.48 | 1 | 0.8634 | 0.8634 | 0.8634 | 0.8634 | 0.0000 | 98.4758 | 85.0229 | 39.0000 | n/a | n/a |
| target=none | 36 | 0.6733 | 0.6731 | 0.5168 | 0.8516 | 0.3333 | 355.2000 | 237.6050 | 26.5000 | n/a | n/a |
| sports=NBA | 57 | 0.7291 | 0.7325 | 0.5774 | 0.8956 | 0.2632 | 282.6200 | 198.8900 | 43.0000 | n/a | n/a |
| sports=NBA+NCAAB | 13 | 0.8489 | 0.7134 | 0.5174 | 0.9162 | 0.3846 | 273.9800 | 183.3000 | 40.0000 | n/a | n/a |
| sports=NBA+NCAAB+NFL+NHL | 11 | 0.5215 | 0.5242 | 0.3132 | 0.7800 | 0.6364 | 1089.1765 | 424.8522 | 21.0000 | n/a | n/a |
| sports=NBA+NCAAB+NHL | 55 | 0.5098 | 0.4849 | 0.3612 | 0.6278 | 0.7091 | 156.2400 | 85.0200 | 35.0000 | n/a | n/a |
| sports=NBA+NFL | 39 | 0.4414 | 0.4498 | 0.3157 | 0.5801 | 0.7692 | 520.0000 | 222.5761 | 42.0000 | n/a | n/a |
| sports=NBA+NFL+NHL | 10 | 0.3119 | 0.3613 | 0.0695 | 0.4942 | 0.8000 | 2331.4494 | 534.5253 | 42.5000 | n/a | n/a |
| sports=NBA+NHL | 36 | 0.7015 | 0.6872 | 0.5986 | 0.8832 | 0.2500 | 99.5298 | 85.0217 | 29.0000 | n/a | n/a |
| sports=NCAAB | 5 | 1.0257 | 1.0231 | 0.9646 | 1.0361 | 0.0000 | 83.9800 | 77.9400 | 22.0000 | n/a | n/a |
| sports=NCAAB+NHL | 18 | 0.6470 | 0.6486 | 0.5255 | 0.7556 | 0.3889 | 405.6900 | 203.6100 | 31.5000 | n/a | n/a |
| ols_log_fill_ratio_on_log_posted | 247 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | -0.2727 | -0.7095 |

## 10. Dabble

Graded Dabble 16-leg slip legs (CLA-089 states; NBA+NHL, Oct 21-Dec 25 2026; pm = market probability). Secondary window, not multi-season. No fresh Dabble 16-leg v2.1 combinatorial resimulation was run in this batch.

| predictor | slice | n | n_clusters | hit | mean_p | brier | logloss | ece10 | calib_slope | hit_lo | hit_hi |
|---|---|---|---|---|---|---|---|---|---|---|---|
| pm | all | 712 | 258.0000 | 0.6320 | 0.6622 | 0.2325 | 0.6588 | 0.0405 | 0.5025 | n/a | n/a |
| pm | sport=NBA | 416 | 140.0000 | 0.6346 | 0.6543 | 0.2245 | 0.6381 | 0.0427 | 0.8863 | n/a | n/a |
| pm | sport=NHL | 296 | 119.0000 | 0.6284 | 0.6732 | 0.2439 | 0.6878 | 0.0653 | 0.0183 | n/a | n/a |
| pm | side=less | 563 | 237.0000 | 0.6199 | 0.6770 | 0.2352 | 0.6648 | 0.0571 | 0.6077 | n/a | n/a |
| pm | side=more | 149 | 73.0000 | 0.6779 | 0.6063 | 0.2224 | 0.6361 | 0.0891 | 0.6530 | n/a | n/a |
| pm | state=BLOW | 75 | 24.0000 | 0.6133 | 0.6324 | 0.2321 | 0.6565 | 0.0386 | 1.5438 | n/a | n/a |
| pm | state=CLEAN | 224 | 73.0000 | 0.5938 | 0.6323 | 0.2417 | 0.6766 | 0.0546 | 0.5888 | n/a | n/a |
| pm | state=NA | 108 | 41.0000 | 0.7222 | 0.7147 | 0.1813 | 0.5394 | 0.0241 | 1.0752 | n/a | n/a |
| pm | state=OT | 63 | 25.0000 | 0.6667 | 0.6726 | 0.2206 | 0.6339 | 0.0863 | 0.5524 | n/a | n/a |
| pm | state=REG | 235 | 97.0000 | 0.6170 | 0.6738 | 0.2511 | 0.7046 | 0.0765 | -0.1501 | n/a | n/a |
| pm | stat=assists | 134 | 80.0000 | 0.6791 | 0.6854 | 0.2162 | 0.6239 | 0.0345 | 0.5747 | n/a | n/a |
| pm | stat=double_double | 30 | 22.0000 | 0.9333 | 0.8747 | 0.0708 | 0.2774 | 0.0649 | n/a | n/a | n/a |
| pm | stat=points | 141 | 90.0000 | 0.5816 | 0.6367 | 0.2531 | 0.7052 | 0.0551 | -0.1337 | n/a | n/a |
| pm | stat=points_rebounds_assists | 32 | 20.0000 | 0.5938 | 0.5846 | 0.2381 | 0.6689 | 0.0397 | n/a | n/a | n/a |
| pm | stat=rebounds | 55 | 31.0000 | 0.6545 | 0.6248 | 0.2343 | 0.6629 | 0.0653 | -0.5472 | n/a | n/a |
| pm | stat=shots_on_goal | 132 | 62.0000 | 0.5909 | 0.6595 | 0.2596 | 0.7237 | 0.0982 | -0.2586 | n/a | n/a |
| pm | stat=threes | 179 | 88.0000 | 0.6034 | 0.6462 | 0.2397 | 0.6723 | 0.0642 | 0.7285 | n/a | n/a |
| pm | floor_0.70 | 195 | n/a | 0.6923 | 0.7872 | n/a | n/a | n/a | n/a | 0.6294 | 0.7584 |
| pm | floor_0.75 | 129 | n/a | 0.7054 | 0.8185 | n/a | n/a | n/a | n/a | 0.6260 | 0.7852 |
| pm | floor_0.80 | 69 | n/a | 0.7826 | 0.8601 | n/a | n/a | n/a | n/a | 0.6865 | 0.8846 |
| pm | floor_0.85 | 32 | n/a | 0.8438 | 0.9034 | n/a | n/a | n/a | n/a | 0.7241 | 0.9630 |
| pm | floor_0.90 | 18 | n/a | 0.8889 | 0.9314 | n/a | n/a | n/a | n/a | 0.7059 | 1.0000 |

ESS-003 2-3 leg Dabble slip simulations (NBA + NHL). Caveat: payouts use Dabble fixed 3x (2-leg) / 6x (3-leg) table; ESS-003 own verdict was NO EDGE because adjusted multipliers for heavy favourites / same-player slips are unobserved. ROI below is therefore not executable evidence.

| sport | variant | fold | n_slips | n_games | date_min | date_max | slip_hit | mean_p_model_hit | mean_p_market_prod | roi_pct | roi_lo_pct | roi_hi_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | D2_S2_indep | fold1 | 3,035 | 392 | 2024-10-23 | 2025-04-13 | 0.8178 | 0.8302 | 0.8115 | 145.3377 | 141.3826 | 149.3209 |
| NBA | D2_S2_indep | fold2 | 3,149 | 394 | 2025-10-22 | 2026-04-12 | 0.8114 | 0.8295 | 0.8122 | 143.4106 | 138.7454 | 148.1031 |
| NBA | D2_S2_sameplayer | fold1 | 3,420 | 434 | 2024-10-22 | 2025-04-13 | 0.8216 | 0.8433 | 0.8122 | 146.4912 | 141.8357 | 151.1367 |
| NBA | D2_S2_sameplayer | fold2 | 3,578 | 428 | 2025-10-21 | 2026-04-12 | 0.8418 | 0.8408 | 0.8147 | 152.5433 | 148.0970 | 157.0125 |
| NBA | D2_S3_indep | fold1 | 2,976 | 388 | 2024-10-23 | 2025-04-13 | 0.8202 | 0.8332 | 0.8201 | 146.0685 | 142.3034 | 150.2372 |
| NBA | D2_S3_indep | fold2 | 3,090 | 396 | 2025-10-22 | 2026-04-12 | 0.8155 | 0.8310 | 0.8181 | 144.6602 | 140.4966 | 148.8231 |
| NBA | D2_S3_sameplayer | fold1 | 3,188 | 433 | 2024-10-22 | 2025-04-13 | 0.8259 | 0.8413 | 0.8178 | 147.7729 | 143.0225 | 152.8190 |
| NBA | D2_S3_sameplayer | fold2 | 3,441 | 426 | 2025-10-21 | 2026-04-12 | 0.8346 | 0.8397 | 0.8190 | 150.3923 | 145.5232 | 155.0430 |
| NBA | D3_S2_indep | fold1 | 1,769 | 238 | 2024-10-23 | 2025-04-13 | 0.7383 | 0.7590 | 0.7339 | 342.9621 | 330.5879 | 355.5140 |
| NBA | D3_S2_indep | fold2 | 1,768 | 241 | 2025-10-22 | 2026-04-12 | 0.7410 | 0.7510 | 0.7277 | 344.5701 | 332.0829 | 357.2401 |
| NBA | D3_S2_sameplayer | fold1 | 3,085 | 408 | 2024-10-23 | 2025-04-13 | 0.8117 | 0.8278 | 0.7933 | 387.0016 | 376.0479 | 397.9937 |
| NBA | D3_S2_sameplayer | fold2 | 3,294 | 408 | 2025-10-22 | 2026-04-12 | 0.8270 | 0.8263 | 0.7964 | 396.1749 | 383.8511 | 407.2009 |
| NBA | D3_S3_indep | fold1 | 1,688 | 238 | 2024-10-23 | 2025-04-13 | 0.7358 | 0.7627 | 0.7450 | 341.4692 | 328.5714 | 353.7963 |
| NBA | D3_S3_indep | fold2 | 1,697 | 246 | 2025-10-22 | 2026-04-12 | 0.7413 | 0.7534 | 0.7357 | 344.7849 | 332.5661 | 359.0061 |
| NBA | D3_S3_sameplayer | fold1 | 2,923 | 407 | 2024-10-23 | 2025-04-13 | 0.8139 | 0.8261 | 0.7989 | 388.3339 | 377.3222 | 398.6806 |
| NBA | D3_S3_sameplayer | fold2 | 3,193 | 406 | 2025-10-22 | 2026-04-12 | 0.8177 | 0.8253 | 0.8006 | 390.6358 | 377.3055 | 402.8379 |
| NHL | D2_S2_indep | fold3 | 350 | 94 | 2026-10-07 | 2026-10-20 | 0.9171 | 0.9223 | 0.8858 | 175.1429 | 165.9692 | 182.4563 |
| NHL | D2_S2_sameplayer | fold1 | 207 | 74 | 2024-10-04 | 2025-04-17 | 0.8889 | 0.9706 | 0.8636 | 166.6667 | 151.8307 | 178.7905 |
| NHL | D2_S2_sameplayer | fold2 | 530 | 87 | 2025-10-07 | 2026-04-16 | 0.9264 | 0.9804 | 0.8690 | 177.9245 | 171.1394 | 184.7170 |
| NHL | D2_S2_sameplayer | fold3 | 350 | 96 | 2026-10-07 | 2026-10-20 | 0.9286 | 0.9925 | 0.8809 | 178.5714 | 169.0803 | 186.3264 |
| NHL | D2_S3_indep | fold3 | 340 | 95 | 2026-10-07 | 2026-10-20 | 0.9265 | 0.9222 | 0.8958 | 177.9412 | 169.2276 | 186.3159 |
| NHL | D2_S3_sameplayer | fold1 | 95 | 52 | 2024-10-04 | 2025-04-17 | 0.8842 | 0.9663 | 0.8761 | 165.2632 | 140.6977 | 183.5338 |
| NHL | D2_S3_sameplayer | fold2 | 256 | 70 | 2025-10-07 | 2026-04-16 | 0.9219 | 0.9758 | 0.8818 | 176.5625 | 166.3780 | 186.2402 |
| NHL | D2_S3_sameplayer | fold3 | 314 | 92 | 2026-10-07 | 2026-10-20 | 0.9586 | 0.9907 | 0.8922 | 187.5796 | 180.7333 | 193.8356 |
| NHL | D3_S2_indep | fold3 | 270 | 85 | 2026-10-07 | 2026-10-20 | 0.8889 | 0.8829 | 0.8313 | 433.3333 | 409.8769 | 454.0694 |
| NHL | D3_S2_sameplayer | fold3 | 350 | 96 | 2026-10-07 | 2026-10-20 | 0.9286 | 0.9872 | 0.8629 | 457.1429 | 438.1606 | 472.6528 |
| NHL | D3_S3_indep | fold3 | 262 | 86 | 2026-10-07 | 2026-10-20 | 0.8893 | 0.8901 | 0.8527 | 433.5878 | 408.9954 | 455.2019 |
| NHL | D3_S3_sameplayer | fold3 | 314 | 92 | 2026-10-07 | 2026-10-20 | 0.9586 | 0.9851 | 0.8740 | 475.1592 | 461.4666 | 487.6712 |
| NBA | D2_S2_indep | ALL_FOLDS | 6,184 | 786 | 2024-10-23 | 2026-04-12 | 0.8145 | 0.8299 | 0.8119 | 144.3564 | 141.1584 | 147.5568 |
| NBA | D2_S2_sameplayer | ALL_FOLDS | 6,998 | 862 | 2024-10-22 | 2026-04-12 | 0.8320 | 0.8420 | 0.8135 | 149.5856 | 146.1499 | 152.8838 |
| NBA | D2_S3_indep | ALL_FOLDS | 6,066 | 784 | 2024-10-23 | 2026-04-12 | 0.8178 | 0.8321 | 0.8191 | 145.3511 | 142.5458 | 148.0445 |
| NBA | D2_S3_sameplayer | ALL_FOLDS | 6,629 | 859 | 2024-10-22 | 2026-04-12 | 0.8304 | 0.8405 | 0.8185 | 149.1326 | 145.6438 | 152.5192 |
| NBA | D3_S2_indep | ALL_FOLDS | 3,537 | 479 | 2024-10-23 | 2026-04-12 | 0.7396 | 0.7550 | 0.7308 | 343.7659 | 334.8885 | 352.9800 |
| NBA | D3_S2_sameplayer | ALL_FOLDS | 6,379 | 816 | 2024-10-23 | 2026-04-12 | 0.8196 | 0.8270 | 0.7949 | 391.7385 | 383.3114 | 399.8338 |
| NBA | D3_S3_indep | ALL_FOLDS | 3,385 | 484 | 2024-10-23 | 2026-04-12 | 0.7386 | 0.7580 | 0.7403 | 343.1315 | 334.0084 | 351.8163 |
| NBA | D3_S3_sameplayer | ALL_FOLDS | 6,116 | 813 | 2024-10-23 | 2026-04-12 | 0.8159 | 0.8257 | 0.7998 | 389.5356 | 381.2062 | 397.7953 |
| NHL | D2_S2_indep | ALL_FOLDS | 350 | 94 | 2026-10-07 | 2026-10-20 | 0.9171 | 0.9223 | 0.8858 | 175.1429 | 165.9692 | 182.4563 |
| NHL | D2_S2_sameplayer | ALL_FOLDS | 1,087 | 257 | 2024-10-04 | 2026-10-20 | 0.9200 | 0.9824 | 0.8718 | 175.9890 | 170.6441 | 180.7816 |
| NHL | D2_S3_indep | ALL_FOLDS | 340 | 95 | 2026-10-07 | 2026-10-20 | 0.9265 | 0.9222 | 0.8958 | 177.9412 | 169.2276 | 186.3159 |
| NHL | D2_S3_sameplayer | ALL_FOLDS | 665 | 214 | 2024-10-04 | 2026-10-20 | 0.9338 | 0.9815 | 0.8859 | 180.1504 | 174.2562 | 185.6721 |
| NHL | D3_S2_indep | ALL_FOLDS | 270 | 85 | 2026-10-07 | 2026-10-20 | 0.8889 | 0.8829 | 0.8313 | 433.3333 | 409.8769 | 454.0694 |
| NHL | D3_S2_sameplayer | ALL_FOLDS | 350 | 96 | 2026-10-07 | 2026-10-20 | 0.9286 | 0.9872 | 0.8629 | 457.1429 | 438.1606 | 472.6528 |
| NHL | D3_S3_indep | ALL_FOLDS | 262 | 86 | 2026-10-07 | 2026-10-20 | 0.8893 | 0.8901 | 0.8527 | 433.5878 | 408.9954 | 455.2019 |
| NHL | D3_S3_sameplayer | ALL_FOLDS | 314 | 92 | 2026-10-07 | 2026-10-20 | 0.9586 | 0.9851 | 0.8740 | 475.1592 | 461.4666 | 487.6712 |

## 11. Files

- Shard outputs: research/agent37_fleet/runs/afl1_first_batch/000..038/output/, batch summary.json
- Aggregates: afl1_first_batch/afl1_all_metrics.csv, afl1_all_strategies.csv, afl1_strategy_tstats.csv, afl1_brier_tstats.csv
- Worker: research/agent37_fleet/jobs/afl1_worker.py; manifest jobs/afl1_manifest.json; input builder jobs/afl1_build_inputs.py; aggregator jobs/afl1_aggregate.py
