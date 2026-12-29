# FBQ-498: NCAAB Alt-Rungs (IDEA-389) - Opposite 0.05-0.35 Fat-Tail Band Under-Dispersion

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=False matched=False (0 matched hist cells); F3 ROI both-cluster pass=False (both=0, gid-only=0); |Delta_AS| reduction pass=False (n=0)
- **Multiplicity:** tests=1830 (with p=1830); BH<=0.05=0; Holm<=0.05=0; families={"hist_score": 832, "f3_score": 832, "f3_taker": 26, "f3_maker": 84, "as_reduction": 36, "shadow_maker": 20}
- **F3 coverage:** quote_time_log unique legs=65,197, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled dates=22; mapped NCAAB totals legs=6,356, games=609, dates=17; outcome agreement=0.9980412837125208; ET slate dates from game_start_utc; Nov 28-29 excluded; real Kalshi asks only; spread<=0.05; exact ceil fees.
- **Guardrails:** fs_parlay_legs NCAAB price_source={'book_game_contract': 68286}; translated_main_fair NCAAB rows=0; real-vig consensus_main built from closing_all_books explicit_close totals (mean books by season audited in JSON); maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows=9,989, NCAAB mapped rows=1,676, dates=10) plus full 17-ET-date real-Kalshi quote panel; raw shadow_quotes.db not touched; read-only SQLite only; no live/API/secrets/git push.

## 1. Data & Fixed Split
- Read-only inputs: `data/cbb/games.parquet`, `team_box_*.parquet`, `closing_lines.parquet`, `closing_all_books.parquet`, `fs_parlay_legs.parquet` (audit only), `data/odds_hist.db` (`?mode=ro` audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (17 settled ET slate dates), Nov 28-29 excluded, zero gid overlap.
- Historical NCAAB games with closing lines: {'2024-25': 5761, '2025-26': 5703, '2023-24': 5443, '2026-27': 2233}; total rows=19,140; full features=103; model specs=13.
- **t2735u invented/tested candidates (T2735U_EXTRA):** ['form_total', 'form_vs_market', 'form_total_x_three', 'form_total_x_early', 'ot_tail_boost', 'close_tail_boost', 'blowout_tail_boost', 'pace_disp_total_sd', 'three_make_match', 'shot_variance_mix', 'foul_x_pace', 'ft_parade_risk', 'abs_total_vs_form', 'conf_three_x_pace', 'rest_x_total_sd', 'pace_form_x']
- **F3 tail panel:** real Kalshi `KXNCAAMBTOTAL` pregame quotes near T-30 per ticker-side; both side spreads <=0.05; bid/ask valid; settled results; mapped to cbb season 2027 games and closing total lines; outcome agreement checked against final scores; far-OVER YES = delta > +1.5 with YES ask in band; far-UNDER NO = delta < -1.5 with NO ask in band.

## 2. Historical F1/F2 OOS Model Comparison vs B1_market_close
- B1_market_close = closing-line-centered constant Student-t fitted on training residuals (real-vig closing total lines; no synthetic translated_main_fair).
- Models = heteroscedastic Student-t (mu=0) on strictly pregame causal rolling PBP/box features; F1/F2 alt-rung grids are all 0.5-point Kalshi lattice lines within +/-45 of closing, filtered to the opposite 0.05-0.35 tail bands.
| spec | fold | n_train | sigma_const | df | used_cols |
|---|---|---|---|---|---|
| B1_market_close | F1 | 5443 | +14.458 | +7.47 | 0 |
| PRIOR_FBQ457 | F1 | 5443 | +14.406 | +7.42 | 9 |
| VOLATILITY | F1 | 5443 | +14.428 | +7.41 | 11 |
| T2735U_NEW | F1 | 5443 | +14.366 | +7.56 | 48 |
| T2735U_EXTRA | F1 | 5443 | +14.392 | +7.36 | 16 |
| FULL | F1 | 5443 | +14.400 | +7.51 | 101 |
| B1_market_close | F2 | 11204 | +14.317 | +7.46 | 0 |
| PRIOR_FBQ457 | F2 | 11204 | +14.184 | +7.50 | 9 |
| VOLATILITY | F2 | 11204 | +14.276 | +7.48 | 11 |
| T2735U_NEW | F2 | 11204 | +14.250 | +7.57 | 48 |
| T2735U_EXTRA | F2 | 11204 | +14.281 | +7.41 | 16 |
| FULL | F2 | 11204 | +14.313 | +7.64 | 101 |

- Hist matched pass cells vs B1_market_close (BH q<=0.05, CI strictly below 0 on both F1 & F2): **0**
- Nearest historical cells (all specs/directions/bands/metrics/clusters):
| test | n | delta model-B1 | CI95 | p | q_bh |
|---|---|---|---|---|---|
| HIST|REBOUND_DEF|far_under_no|15_25|brier|gid|F1 | 69132 | +0.000263 | [+0.00011, +0.00044] | +0.0010 | +0.1829 |
| HIST|REBOUND_DEF|far_under_no|15_25|brier|date|F1 | 69132 | +0.000263 | [+0.00010, +0.00042] | +0.0010 | +0.1829 |
| HIST|REBOUND_DEF|far_under_no|15_25|logloss|date|F1 | 69132 | +0.000858 | [+0.00035, +0.00140] | +0.0010 | +0.1829 |
| HIST|REBOUND_DEF|far_under_no|15_25|logloss|gid|F1 | 69132 | +0.000858 | [+0.00034, +0.00135] | +0.0020 | +0.2814 |
| HIST|REBOUND_DEF|far_over_yes|25_35|brier|date|F1 | 51849 | -0.000205 | [-0.00035, -0.00007] | +0.0030 | +0.3430 |
| HIST|REBOUND_DEF|far_under_no|all_05_35|logloss|date|F1 | 247723 | +0.000702 | [+0.00021, +0.00119] | +0.0030 | +0.3430 |
| HIST|REBOUND_DEF|far_under_no|all_05_35|brier|date|F1 | 247723 | +0.000172 | [+0.00007, +0.00029] | +0.0040 | +0.4065 |
| HIST|REBOUND_DEF|far_under_no|all_05_35|logloss|gid|F1 | 247723 | +0.000702 | [+0.00023, +0.00116] | +0.0040 | +0.4065 |
| HIST|REBOUND_DEF|far_under_no|05_15|brier|date|F1 | 126742 | +0.000129 | [+0.00004, +0.00023] | +0.0050 | +0.4157 |
| HIST|REBOUND_DEF|far_over_yes|25_35|logloss|date|F1 | 51849 | -0.000493 | [-0.00084, -0.00017] | +0.0060 | +0.4390 |
| HIST|REBOUND_DEF|far_over_yes|25_35|brier|gid|F1 | 51849 | -0.000205 | [-0.00035, -0.00005] | +0.0060 | +0.4390 |
| HIST|REBOUND_DEF|far_under_no|all_05_35|brier|gid|F1 | 247723 | +0.000172 | [+0.00006, +0.00029] | +0.0060 | +0.4390 |

## 3. F3 Real-Ask Opposite Fat-Tail Panel & Taker Arms
- KXNCAAMBTOTAL F3 settled mapped legs=6356, games=609, ET dates=17, alt legs=6263; market-implied sigma (normal proxy) median=+16.17 vs realized residual sd=+16.72 (mean resid=+0.17); mean mid=+0.5198; model mean=+0.5181; B1 mean=+0.5180; realized YES rate=+0.5131.
- **Structural finding:** F3 Kalshi total mids imply sigma near realized dispersion (not 13.14 under-dispersion in this Dec-2026 sample); real-ask tail legs below show hit rate < ask and negative gross/net taker ROI.

| arm | n | games | dates | avg_ask | hit | net ROI | CI gid | CI date | p gid |
|---|---|---|---|---|---|---|---|---|---|
| far_over_yes|all_05_35 | 2591 | 602 | 17 | +0.153 | +0.1262 | -23.8224% | [-37.50%, -9.32%] | [-38.03%, -1.23%] | +0.0050 |
| far_over_yes|05_15 | 1432 | 588 | 17 | +0.102 | +0.0852 | -24.0017% | [-43.92%, -2.78%] | [-40.46%, +2.52%] | +0.0300 |
| far_over_yes|15_25 | 834 | 509 | 17 | +0.187 | +0.1547 | -23.8399% | [-39.24%, -7.43%] | [-40.94%, -2.24%] | +0.0050 |
| far_over_yes|25_35 | 312 | 252 | 17 | +0.283 | +0.2340 | -22.7840% | [-39.95%, -3.36%] | [-39.36%, +4.99%] | +0.0170 |
| far_under_no|all_05_35 | 3099 | 607 | 17 | +0.167 | +0.1620 | -10.7682% | [-24.29%, +3.04%] | [-26.16%, +1.68%] | +0.1289 |
| far_under_no|05_15 | 1494 | 601 | 17 | +0.096 | +0.0944 | -10.9061% | [-32.29%, +10.22%] | [-35.90%, +11.49%] | +0.3478 |
| far_under_no|15_25 | 956 | 597 | 17 | +0.193 | +0.1925 | -7.9033% | [-22.36%, +7.60%] | [-22.29%, +3.56%] | +0.3388 |
| far_under_no|25_35 | 612 | 489 | 17 | +0.292 | +0.2680 | -14.0641% | [-27.17%, -1.12%] | [-26.64%, -3.05%] | +0.0390 |
| both|all_05_35 | 5690 | 609 | 17 | +0.161 | +0.1457 | -16.4180% | [-25.22%, -7.40%] | [-24.76%, -7.70%] | +0.0010 |

## 4. Maker Fill-Conditional Simulation (Adverse Selection)
- Full 17-ET-date real-Kalshi quote panel: windows early T-240..T-60 (target T-150) and late T-60..T-5 (target T-30); strict fill rule min ask <= L pre-tip; policies at_bid / bid+1c passive / mid-1c passive; exact ceil maker fee 0.0175.
- Shadow replication: `fbq404_work/shadow_sim.parquet` rows=9,989, NCAAB total rows=1,758, mapped rows=1,676, dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']
| arm | n | fills | dates | fill_rate | y_fill | adv_vs_all | ROI_fill | CI gid/gid | q_bh |
|---|---|---|---|---|---|---|---|---|---|
| far_under_no|all_05_35|late|bid | 38 | 6 | 11 | +0.158 | +0.6667 | +0.2719 | +95.1220% | [-42.53%, +198.51%] | +0.8403 |
| far_under_no|all_05_35|late|mid1c | 38 | 6 | 11 | +0.158 | +0.6667 | +0.2719 | +95.1220% | [-42.24%, +197.62%] | +0.8403 |
| far_under_no|all_05_35|late|bid1c | 38 | 10 | 11 | +0.263 | +0.6000 | +0.2053 | +71.9198% | [-18.37%, +157.90%] | +0.8403 |
| far_over_yes|05_15|early|bid | 1319 | 59 | 17 | +0.045 | +0.1525 | +0.0699 | +50.7538% | [-60.24%, +193.64%] | +0.8684 |
| far_over_yes|05_15|early|mid1c | 1319 | 81 | 17 | +0.061 | +0.1358 | +0.0532 | +36.4764% | [-49.67%, +132.82%] | +0.8896 |
| far_under_no|05_15|early|bid | 1329 | 61 | 17 | +0.046 | +0.1148 | +0.0290 | +25.8993% | [-54.24%, +124.76%] | +0.9221 |
| far_under_no|05_15|early|mid1c | 1329 | 80 | 17 | +0.060 | +0.1125 | +0.0267 | +23.4568% | [-52.91%, +112.27%] | +0.9221 |
| far_under_no|05_15|early|bid1c | 1329 | 240 | 17 | +0.181 | +0.1083 | +0.0226 | +12.8472% | [-33.24%, +64.89%] | +0.9235 |
| far_under_no|15_25|late|bid1c | 943 | 160 | 17 | +0.170 | +0.2125 | +0.0174 | +9.5361% | [-24.51%, +45.80%] | +0.9248 |
| far_under_no|05_15|late|bid1c | 1413 | 158 | 17 | +0.112 | +0.1139 | +0.0219 | +11.5242% | [-49.91%, +87.77%] | +0.9727 |
| far_under_no|15_25|late|bid | 943 | 55 | 17 | +0.058 | +0.2000 | +0.0049 | +1.9462% | [-56.38%, +66.52%] | +1.0000 |
| far_under_no|15_25|late|mid1c | 943 | 61 | 17 | +0.065 | +0.1967 | +0.0016 | +0.9251% | [-54.79%, +64.24%] | +1.0000 |

- FBQ-404 shadow top cells:
| arm | n | fills | dates | fill_rate | adv_vs_all | ROI_fill | CI gid |
|---|---|---|---|---|---|---|---|
| far_under_no|15_25|shadow_all|bid1c | 63 | 18 | 8 | +0.286 | -0.0238 | +35.1351% | [-66.67%, +164.16%] |
| far_over_yes|15_25|shadow_all|bid1c | 78 | 10 | 7 | +0.128 | +0.1590 | +62.1622% | [-100.00%, +240.44%] |
| far_over_yes|15_25|shadow_all|bid | 78 | 3 | 7 | +0.038 | +0.1923 | +72.4138% | [-100.00%, +354.55%] |
| far_over_yes|05_15|shadow_all|bid1c | 187 | 24 | 9 | +0.128 | +0.0180 | +22.9508% | [-100.00%, +168.47%] |
| far_over_yes|05_15|shadow_all|bid | 187 | 7 | 9 | +0.037 | +0.0359 | +56.2500% | [-100.00%, +365.57%] |
| far_under_no|05_15|shadow_all|bid1c | 57 | 15 | 6 | +0.263 | +0.0105 | +40.8451% | [-100.00%, +294.74%] |
| far_under_no|05_15|shadow_all|bid | 57 | 1 | 6 | +0.018 | -0.1228 | -100.0000% | [-100.00%, -100.00%] |
| far_under_no|15_25|shadow_all|bid | 63 | 5 | 8 | +0.079 | -0.1016 | -7.4074% | [-100.00%, +257.14%] |

## 5. Multiplicity, Gates & Verdict
- Formal tests: **1830**; BH q<=0.05=0; Holm q<=0.05=0.
- **EDGE gate -> FAIL**: requires matched F1&F2 beat vs B1_market_close on Brier/logloss (clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 (both cluster CIs >0, BH q<=0.05).
- **DEPLOYABLE FIX gate -> FAIL**: requires matched F1&F2 beat vs B1_market_close or significant |Delta_AS| reduction (F3, q<=0.05, n_fill>=20); tautological bust-reduction does not qualify.
- **Verdict: NO EDGE**

## 6. Frozen Evaluator / Blind Recompute
- Primary F3 tail diagnostic `F3_NCAAB_TAIL_05_35_FULL` rows=11330; metrics={"n": 11330, "brier": 0.11949724258795376, "brier_model": 0.11949724258795376, "brier_market": 0.1195930803177405, "brier_skill_vs_market": 0.0008013651754108508, "log_loss": 0.39612124997087617, "ece_10bin": 0.00757780283662092, "roi_pre_fee": -0.09528762467169644, "roi_post_fee": -0.14992924260593726, "hit_rate": 0.14492497793468667, "p_value_roi_post_fee_le0": 0.9965017491254373}
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 11330, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 11330, "claimed": 11330.0, "units": "count", "recomputed": 11330, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.11949724258795376, "claimed": 0.11949724258795376, "units": "fraction", "recomputed": 0.11949724258795376, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.39612124997087617, "; temp prediction CSV/JSON deleted after run.

## 7. Limitations, Why Missed, Next Hypothesis
- Historical NCAAB local data has main closing lines only (no historical alt-rung real-vig quotes); F1/F2 alt-rung grids use closing-line-centered constant Student-t B1_market_close fitted per fold on training residuals, never synthetic translated_main_fair rows. Real-vig consensus_main from closing_all_books is used for main-line calibration/audit only.
- F3 real Kalshi quotes cover 17 settled ET slate dates (15+ gate passed) for mapped NCAAB totals; unmapped game keys (~20% tickers, 20 of 215 fuzzy-unmapped gids) are excluded if no outcome-validated cbb game match exists.
- Team total markets have no player DNP rows; all settled team-total games with final scores are included (DNP exclusion is not applicable).
- Maker sim uses conservative exact ceil maker fee rate 0.0175 (0.07/4 stress), strict pre-tip line-crossing fill rule min ask <= L, and shadow_sim covers only 10 ET dates; full quote-panel maker frontier covers 17 ET dates. Raw shadow_quotes.db was not touched.
- All formal cells (hist scoring, F3 scoring vs B1/Kalshi mid, F3 taker ROI, full maker frontier, shadow maker replication, |Delta_AS| reduction) enter the global BH/Holm family; many cells are small or low-fill, so CIs are wide.
- Heteroscedastic Student-t models keep mu=0 (centered on closing line) as in FBQ-457/460/465; they model variance/tail shape only, not line direction.
- **Why it missed / gates:** State actual gates: see hist_pass/matched_hist_specs and f3_roi_pass_both. The opposite 0.05-0.35 fat-tail band may be overpriced rather than underpriced in F3 real Kalshi asks (hit rate below ask, negative gross taker ROI), and heteroscedastic variance features must beat closing-line B1_market_close on both F1 and F2 with BH q<=0.05.
- **Next hypothesis:** Re-test fat-tail under-dispersion on a pre-registered forward window using actual alt-rung consensus quotes (multi-book) rather than closing-line extensions, and test whether the opposite tail is a favorite-longshot overpricing (short-tail fade) instead of an under-dispersion harvest.
- **Artifacts:** script `fbq498_ncaab_alt_rung_opposite_tail_5_35c_underdispersion.py`, JSON `fbq498_ncaab_alt_rung_opposite_tail_5_35c_underdispersion.json`, MD `fbq498_ncaab_alt_rung_opposite_tail_5_35c_underdispersion.md`.
