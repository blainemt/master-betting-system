# FBQ-570 — Flipping Sharp-Book Steam & Cross-Series IV Divergence Into a Fill-Conditional Maker Cancel/Widen Toxic-Flow Shield

**Date:** 2026-12-25 | **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | Research only; zero live wiring.

## 1. Data audits, coverage & guardrails

- F3 global audit: **62,066** unique real-Kalshi tickers over **23** ET dates (2026-12-03..2026-12-26); `results.jsonl` rows=30,799, settled=30,434 over 22 ET dates; 15+ date / 23k+ leg gate=**True**.
- F3 target entry panel (T-15..T-60m, nearest T-30m; real Kalshi bids/asks, spread<=0.05): rows=55,752, band 35-65c rows=3,941, dates=17, games=846, DNP excluded=480.
- Historical F1/F2: NCAAB closing-line game panel rows=83,638 (ML/spread/total, 35-65c band, real-vig closing book lines); NBA consensus_main prop panel rows=145,607 (band rows include both YES/NO sides), `odds_hist.db` read-only URI: prop_lines=689912, NBA sharp-steam mapped keys=155, DNP excluded=0.
- CoS-064 guardrails: (1) zero `translated_main_fair` rows used (file has 631421 banned rows); real-vig consensus_main / real-vig closing book lines / real Kalshi asks only; (2) ET `slate_date` from UTC->America/New_York everywhere; Nov 28-29 excluded; full 15+ ET-date / 23k+ leg F3 gate; (3) maker simulation uses `maker_fill_simulator.py` fill-conditional rules on both full F3 real Kalshi quotes and `fbq404_work/shadow_sim.parquet` (shadow rows=9,989, dates=10 <15 => diagnostic only).

## 2. Features, models & toxic-flow shield rules

- F1/F2 cross-series IV models (NCAAB/NFL closing): `B1_market_close` = real-vig closing fair probability; `M_CLOSE` = logistic recalibration of logit(B1); `M_XSIV` adds ML-spread gap, log spread/ML implied-sigma ratio, total-vs-prior and spread-vs-prior divergence; `M_T2735U` adds signed team/oriented cross-series gaps, total prior divergence and interactions. NBA consensus_main panel uses `odds_hist.db` sharp-book (betonlineag/fanduel) steam events vs soft-book response (stale/fresh) and consensus f_* priors.
- F3 causal features at entry (strictly prior + entry snapshot): sharp-steam proxies (mid/model opening-to-entry steam, velocity, stale lag), cross-series IV divergence (NCAAB ML/spread/total probit ladder `mean_gap_sigma`, `log_var_div`; NBA 4-market player-ladder `xs_iv_z`; NHL ladder cross-sectional IV), model-market gap, quote-cadence burst/staleness, spread-widening vs open/prior, order-book size imbalance shock, and a fixed-scale composite toxicity score (no outcome fitting).
- Maker shield rules (a priori thresholds): CANCEL/XS_HI/CAD_HI/COMP_HI stop posting on toxic entries; WIDEN_* lower the passive limit by 1c on toxic entries. Fill rule: strict future minimum side ask <= L before tip; exact ceil maker fee 0.0175*p*(1-p).

## 3. F1/F2 OOS walk-forward results vs B1_market_close

dBrier/dLogLoss > 0 means model beats B1_market_close. Full formal cells are in the metrics JSON.

| source | fold | group | model | arm | n | dBrier | dBrier CI(gid) | dLogLoss | q_gid |
|---|---|---|---|---|---|---|---|---|---|
| hist_close | F1 | ALL | M_CLOSE | BAND_ALL | 28534 | -0.00000 | [-0.00001, 0.00001] | -0.00000 | 1.0000 |
| hist_close | F1 | ALL | M_CLOSE | XS_GAP_GE2 | 27176 | -0.00000 | [-0.00001, 0.00001] | -0.00000 | 1.0000 |
| hist_close | F1 | ALL | M_CLOSE | XS_DIV_HI | 6860 | 0.00001 | [-0.00002, 0.00003] | 0.00001 | 1.0000 |
| hist_close | F1 | ALL | M_XSIV | BAND_ALL | 28534 | -0.00000 | [-0.00001, 0.00001] | -0.00000 | 1.0000 |
| hist_close | F1 | ALL | M_XSIV | XS_GAP_GE2 | 27176 | -0.00000 | [-0.00001, 0.00001] | -0.00000 | 1.0000 |
| hist_close | F1 | ALL | M_XSIV | XS_DIV_HI | 6860 | 0.00001 | [-0.00002, 0.00003] | 0.00001 | 1.0000 |
| hist_close | F1 | ALL | M_T2735U | BAND_ALL | 28534 | -0.00007 | [-0.00015, 0.00001] | -0.00013 | 1.0000 |
| hist_close | F1 | ALL | M_T2735U | XS_GAP_GE2 | 27176 | -0.00007 | [-0.00015, 0.00002] | -0.00013 | 1.0000 |
| hist_close | F1 | ALL | M_T2735U | XS_DIV_HI | 6860 | -0.00004 | [-0.00018, 0.00010] | -0.00008 | 1.0000 |
| hist_close | F1 | NCAAB | M_CLOSE | BAND_ALL | 27130 | 0.00000 | [-0.00002, 0.00003] | 0.00001 | 1.0000 |
| hist_close | F1 | NCAAB | M_CLOSE | XS_GAP_GE2 | 25844 | 0.00000 | [-0.00002, 0.00003] | 0.00001 | 1.0000 |
| hist_close | F1 | NCAAB | M_CLOSE | XS_DIV_HI | 6140 | -0.00001 | [-0.00005, 0.00004] | -0.00002 | 1.0000 |
| hist_close | F1 | NCAAB | M_XSIV | BAND_ALL | 27130 | 0.00000 | [-0.00002, 0.00003] | 0.00001 | 1.0000 |
| hist_close | F1 | NCAAB | M_XSIV | XS_GAP_GE2 | 25844 | 0.00000 | [-0.00002, 0.00003] | 0.00001 | 1.0000 |
| hist_close | F1 | NCAAB | M_XSIV | XS_DIV_HI | 6140 | -0.00001 | [-0.00005, 0.00004] | -0.00002 | 1.0000 |
| hist_close | F1 | NCAAB | M_T2735U | BAND_ALL | 27130 | -0.00007 | [-0.00014, 0.00001] | -0.00013 | 1.0000 |
| hist_close | F1 | NCAAB | M_T2735U | XS_GAP_GE2 | 25844 | -0.00007 | [-0.00015, 0.00002] | -0.00014 | 1.0000 |
| hist_close | F1 | NCAAB | M_T2735U | XS_DIV_HI | 6140 | -0.00006 | [-0.00021, 0.00010] | -0.00011 | 1.0000 |
| hist_close | F1 | NFL | M_CLOSE | BAND_ALL | 1404 | 0.00088 | [-0.00113, 0.00281] | 0.00197 | 1.0000 |
| hist_close | F1 | NFL | M_CLOSE | XS_GAP_GE2 | 1332 | 0.00104 | [-0.00112, 0.00313] | 0.00230 | 1.0000 |
| hist_close | F1 | NFL | M_CLOSE | XS_DIV_HI | 380 | -0.00162 | [-0.00523, 0.00169] | -0.00354 | 1.0000 |
| hist_close | F1 | NFL | M_XSIV | BAND_ALL | 1404 | 0.00088 | [-0.00116, 0.00294] | 0.00197 | 1.0000 |
| hist_close | F1 | NFL | M_XSIV | XS_GAP_GE2 | 1332 | 0.00104 | [-0.00118, 0.00319] | 0.00230 | 1.0000 |
| hist_close | F1 | NFL | M_XSIV | XS_DIV_HI | 380 | -0.00162 | [-0.00517, 0.00165] | -0.00354 | 1.0000 |
| hist_close | F1 | NFL | M_T2735U | BAND_ALL | 1404 | 0.00095 | [-0.00121, 0.00299] | 0.00211 | 1.0000 |
| hist_close | F1 | NFL | M_T2735U | XS_GAP_GE2 | 1332 | 0.00111 | [-0.00107, 0.00328] | 0.00244 | 1.0000 |
| hist_close | F1 | NFL | M_T2735U | XS_DIV_HI | 380 | -0.00180 | [-0.00546, 0.00143] | -0.00390 | 1.0000 |
| hist_close | F2 | ALL | M_CLOSE | BAND_ALL | 28162 | -0.00000 | [-0.00000, 0.00000] | -0.00000 | 1.0000 |
| hist_close | F2 | ALL | M_CLOSE | XS_GAP_GE2 | 27136 | -0.00000 | [-0.00000, 0.00000] | -0.00000 | 1.0000 |
| hist_close | F2 | ALL | M_CLOSE | XS_DIV_HI | 5940 | 0.00000 | [-0.00000, 0.00000] | 0.00000 | 1.0000 |
| hist_close | F2 | ALL | M_XSIV | BAND_ALL | 28162 | -0.00000 | [-0.00000, 0.00000] | -0.00000 | 1.0000 |
| hist_close | F2 | ALL | M_XSIV | XS_GAP_GE2 | 27136 | -0.00000 | [-0.00000, 0.00000] | -0.00000 | 1.0000 |
| hist_close | F2 | ALL | M_XSIV | XS_DIV_HI | 5940 | 0.00000 | [-0.00000, 0.00000] | 0.00000 | 1.0000 |
| hist_close | F2 | ALL | M_T2735U | BAND_ALL | 28162 | 0.00000 | [-0.00000, 0.00001] | 0.00001 | 1.0000 |
| hist_close | F2 | ALL | M_T2735U | XS_GAP_GE2 | 27136 | 0.00000 | [-0.00000, 0.00001] | 0.00001 | 1.0000 |
| hist_close | F2 | ALL | M_T2735U | XS_DIV_HI | 5940 | 0.00000 | [-0.00001, 0.00001] | 0.00001 | 1.0000 |
| hist_close | F2 | NCAAB | M_CLOSE | BAND_ALL | 26744 | 0.00001 | [-0.00002, 0.00004] | 0.00002 | 1.0000 |
| hist_close | F2 | NCAAB | M_CLOSE | XS_GAP_GE2 | 25718 | 0.00001 | [-0.00001, 0.00004] | 0.00003 | 1.0000 |
| hist_close | F2 | NCAAB | M_CLOSE | XS_DIV_HI | 5222 | -0.00002 | [-0.00008, 0.00003] | -0.00005 | 1.0000 |
| hist_close | F2 | NCAAB | M_XSIV | BAND_ALL | 26744 | 0.00001 | [-0.00002, 0.00004] | 0.00002 | 1.0000 |
| hist_close | F2 | NCAAB | M_XSIV | XS_GAP_GE2 | 25718 | 0.00001 | [-0.00001, 0.00004] | 0.00003 | 1.0000 |
| hist_close | F2 | NCAAB | M_XSIV | XS_DIV_HI | 5222 | -0.00002 | [-0.00009, 0.00004] | -0.00005 | 1.0000 |
| hist_close | F2 | NCAAB | M_T2735U | BAND_ALL | 26744 | 0.00002 | [-0.00001, 0.00006] | 0.00005 | 1.0000 |
| hist_close | F2 | NCAAB | M_T2735U | XS_GAP_GE2 | 25718 | 0.00003 | [-0.00001, 0.00006] | 0.00006 | 1.0000 |
| hist_close | F2 | NCAAB | M_T2735U | XS_DIV_HI | 5222 | -0.00001 | [-0.00008, 0.00005] | -0.00003 | 1.0000 |
| hist_close | F2 | NFL | M_CLOSE | BAND_ALL | 1418 | -0.00083 | [-0.00315, 0.00132] | -0.00180 | 1.0000 |
| hist_close | F2 | NFL | M_CLOSE | XS_GAP_GE2 | 1418 | -0.00083 | [-0.00302, 0.00127] | -0.00180 | 1.0000 |
| hist_close | F2 | NFL | M_CLOSE | XS_DIV_HI | 412 | -0.00356 | [-0.00768, 0.00068] | -0.00784 | 1.0000 |
| hist_close | F2 | NFL | M_XSIV | BAND_ALL | 1418 | -0.00083 | [-0.00316, 0.00130] | -0.00180 | 1.0000 |
| hist_close | F2 | NFL | M_XSIV | XS_GAP_GE2 | 1418 | -0.00083 | [-0.00298, 0.00133] | -0.00180 | 1.0000 |
| hist_close | F2 | NFL | M_XSIV | XS_DIV_HI | 412 | -0.00356 | [-0.00776, 0.00054] | -0.00784 | 1.0000 |
| hist_close | F2 | NFL | M_T2735U | BAND_ALL | 1418 | -0.00107 | [-0.00368, 0.00135] | -0.00230 | 1.0000 |
| hist_close | F2 | NFL | M_T2735U | XS_GAP_GE2 | 1418 | -0.00107 | [-0.00370, 0.00141] | -0.00230 | 1.0000 |
| hist_close | F2 | NFL | M_T2735U | XS_DIV_HI | 412 | -0.00477 | [-0.00928, 0.00007] | -0.01028 | 1.0000 |
| hist_nba | F1 | NBA_PROP | M_CLOSE | BAND_ALL | 48764 | -0.00000 | [-0.00013, 0.00012] | -0.00000 | 1.0000 |
| hist_nba | F1 | NBA_PROP | M_CLOSE | STEAM_ANY | 37 | -0.00068 | [-0.00595, 0.00520] | -0.00153 | 1.0000 |
| hist_nba | F1 | NBA_PROP | M_CLOSE | STEAM_FRESH | 25 | -0.00198 | [-0.00731, 0.00438] | -0.00403 | 1.0000 |
| hist_nba | F1 | NBA_PROP | M_STEAM | BAND_ALL | 48764 | -0.00016 | [-0.00036, 0.00001] | -0.00253 | 1.0000 |
| hist_nba | F1 | NBA_PROP | M_STEAM | STEAM_ANY | 37 | -0.21275 | [-0.34912, -0.07380] | -3.33518 | 1.0000 |
| hist_nba | F1 | NBA_PROP | M_STEAM | STEAM_FRESH | 25 | -0.26603 | [-0.41281, -0.09987] | -3.61204 | 1.0000 |

Passing F1/F2 cells (both Brier and log-loss, clustered 95% CI>0, BH q<=0.05): **0**.

## 4. F3 Dec-2026 real Kalshi asks: calibration, taker and maker shield

| group | arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | dBrier (model vs B1 close) |
|---|---|---|---|---|---|---|---|---|
| ALL | BAND_ALL | 3941 | 17 | 0.4849 | 0.4929 | -0.0546 | [-0.0629, -0.0459] | -0.0313 |
| ALL | STEAM_HI | 1814 | 17 | 0.4906 | 0.4984 | -0.0536 | [-0.0667, -0.0409] | -0.0445 |
| ALL | XS_HI | 531 | 16 | 0.4840 | 0.4877 | -0.0466 | [-0.0748, -0.0178] | -0.0245 |
| ALL | CAD_HI | 2694 | 17 | 0.4870 | 0.4955 | -0.0552 | [-0.0671, -0.0443] | -0.0339 |
| ALL | COMP_HI | 2779 | 17 | 0.4894 | 0.4960 | -0.0516 | [-0.0603, -0.0432] | -0.0373 |
| ALL | COMP_VHI | 1455 | 17 | 0.4976 | 0.5005 | -0.0440 | [-0.0524, -0.0350] | -0.0585 |
| ALL | COMP_LO | 502 | 17 | 0.4721 | 0.4834 | -0.0621 | [-0.0960, -0.0271] | -0.0143 |

- F3 taker ROI pass cells (n_dates>=15, CI>0, BH q<=0.05): **0**; F3 calibration pass cells vs B1_market_close: **0**.

### Maker fill-conditional baseline (F3 real Kalshi quotes, strict future min ask <= L)

| group | posting | n | n_fill | y_all | y_fill | adverse_vs_all | ROI fill ceil | n_dates |
|---|---|---|---|---|---|---|---|---|
| ALL | bid | 44 | 9 | 0.5000 | 0.8889 | 0.3889 | 0.6393 | 3 |
| ALL | bid1c | 44 | 10 | 0.5000 | 0.9000 | 0.4000 | 0.7078 | 3 |

### Maker toxic-flow shield (delta-AS improvement = |AS_base| - |AS_shield|; positive is better)

| group | posting | arm | n | n_fill | |AS| base | |AS| shield | improve | CI(gid) | ROI fill shield | ROI lift | q_gid(AS) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | bid | CANCEL_XS_HI | 44 | 9 | 0.3889 | 0.3889 | 0.0000 | [0.0000, 0.0000] | 0.6393 | 0.0000 | 1.0000 |
| ALL | bid | WIDEN_STEAM_HI | 44 | 4 | 0.3889 | 0.5000 | -0.1111 | [-0.4286, 0.0000] | 0.8433 | 0.2040 | 1.0000 |
| ALL | bid | WIDEN_COMP_HI | 44 | 3 | 0.3889 | 0.5000 | -0.1111 | [-0.4000, 0.0000] | 0.9868 | 0.3474 | 1.0000 |
| ALL | bid1c | CANCEL_XS_HI | 44 | 10 | 0.4000 | 0.4000 | 0.0000 | [0.0000, 0.0000] | 0.7078 | 0.0000 | 1.0000 |
| ALL | bid1c | WIDEN_STEAM_HI | 44 | 4 | 0.4000 | 0.5000 | -0.1000 | [-0.3321, 0.0000] | 0.8433 | 0.1355 | 1.0000 |
| ALL | bid1c | WIDEN_COMP_HI | 44 | 3 | 0.4000 | 0.5000 | -0.1000 | [-0.2857, 0.0000] | 0.9868 | 0.2790 | 1.0000 |

AS-improvement pass cells (n_dates>=15, n_fill>=20, CI>0 both clusters, BH q<=0.05): **0**; F3 maker ROI pass cells: **0**.

## 5. Mandatory shadow_sim.parquet fill-conditional benchmark (Guardrail 3, diagnostic)

- shadow_sim rows=9,989, ET dates=10 (2026-12-08..2026-12-21); band 35-65 rows=1,805, game-series band rows=1,327; feature join coverage=1.000. shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); diagnostic Guardrail-3 fill-conditional simulation only.

| scope | posting | n | n_fill | y_all | y_fill | adverse_vs_all | ROI fill ceil |
|---|---|---|---|---|---|---|---|
| all_series | bid | 1805 | 361 | 0.48920 | 0.48476 | -0.00443 | -0.01768 |
| all_series | bid1c | 1805 | 535 | 0.48920 | 0.47477 | -0.01443 | -0.03638 |
| game_series | bid | 1327 | 273 | 0.48832 | 0.50916 | 0.02084 | 0.02048 |
| game_series | bid1c | 1327 | 388 | 0.48832 | 0.48969 | 0.00137 | -0.02117 |

| shadow scope | posting | arm | n_fill | |AS| base | |AS| shield | improve | CI(gid) | ROI shield | ROI lift |
|---|---|---|---|---|---|---|---|---|---|
| all_series | bid | CANCEL_STEAM_HI | 181 | 0.0044 | 0.0524 | -0.0480 | [-0.0967, 0.0416] | -0.1026 | -0.0849 |
| all_series | bid | CANCEL_XS_HI | 315 | 0.0044 | 0.0071 | -0.0027 | [-0.0277, 0.0237] | -0.0045 | 0.0132 |
| all_series | bid | CANCEL_CAD_HI | 102 | 0.0044 | 0.0610 | -0.0565 | [-0.1325, 0.0379] | -0.1133 | -0.0956 |
| all_series | bid | CANCEL_COMP_HI | 71 | 0.0044 | 0.0457 | -0.0412 | [-0.1478, 0.0395] | -0.1012 | -0.0835 |
| all_series | bid | WIDEN_STEAM_HI | 248 | 0.0044 | 0.0094 | -0.0049 | [-0.0407, 0.0244] | -0.0116 | 0.0061 |
| all_series | bid | WIDEN_COMP_HI | 180 | 0.0044 | 0.0059 | -0.0014 | [-0.0526, 0.0308] | 0.0071 | 0.0247 |
| all_series | bid1c | CANCEL_STEAM_HI | 281 | 0.0144 | 0.0511 | -0.0367 | [-0.0747, 0.0213] | -0.0920 | -0.0557 |
| all_series | bid1c | CANCEL_XS_HI | 463 | 0.0144 | 0.0108 | 0.0036 | [-0.0152, 0.0145] | -0.0404 | -0.0040 |
| all_series | bid1c | CANCEL_CAD_HI | 176 | 0.0144 | 0.0492 | -0.0347 | [-0.0908, 0.0252] | -0.0834 | -0.0470 |
| all_series | bid1c | CANCEL_COMP_HI | 132 | 0.0144 | 0.0429 | -0.0285 | [-0.1015, 0.0290] | -0.0775 | -0.0411 |
| all_series | bid1c | WIDEN_STEAM_HI | 358 | 0.0144 | 0.0143 | 0.0001 | [-0.0323, 0.0203] | -0.0156 | 0.0207 |
| all_series | bid1c | WIDEN_COMP_HI | 258 | 0.0144 | 0.0086 | 0.0059 | [-0.0446, 0.0270] | 0.0096 | 0.0460 |

## 6. Multiplicity, frozen evaluator & gates

- Formal tests=240; B=2000 game- and ET-date-clustered bootstrap; BH<=0.05 gid=0, date=0; Holm<=0.05 gid=0, date=0.
- **EDGE gate -> FAIL**; **DEPLOYABLE FIX gate -> FAIL**; verdict=NO EDGE.
- Frozen evaluator: rows=3488, dates=17, metrics={"n": 3488, "brier": 0.2683907, "brier_model": 0.2683907, "brier_market": 0.23712147, "brier_skill_vs_market": -0.13187006, "log_loss": 0.7470069, "ece_10bin": 0.14714867, "roi_pre_fee": -0.02129835, "roi_post_fee": -0.05943596, "hit_rate": 0.48451835, "p_value_roi_post_fee_le0": 1.0}.
- Blind recompute: result=PROMOTE_OK, n_recomputed=3488, split={"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}.

## 7. Limitations & disclosures

- FBQ-570 branches FBQ-533/532 (both NO EDGE as taker); this study tests the inverse maker cancel/widen toxic-flow shield mechanism, not a taker chase.
- data/odds_hist.db contains player-prop markets only (no game-level ML/spread/total, zero NCAAB); historical game cross-series tests use real-vig closing book lines (NCAAB data/cbb/closing_lines.parquet, NFL data/raw/nfl_games.csv); NBA historical prop tests use real-vig consensus_main only.
- F3 sharp-steam proxies come from Kalshi model_p / mid opening-to-entry trajectories because quote_time_log has no sharp sportsbook quotes; cross-series IV divergence uses Kalshi ML/spread/total and player prop ladders at the entry snapshot.
- shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); Guardrail-3 simulation is diagnostic only and is not used for an EDGE or DEPLOYABLE FIX claim.
- Toxicity thresholds are fixed a priori (no outcome fitting); formal cells receive global BH and Holm multiplicity correction across all historical, F3 calibration/taker and maker shield tests.
- Zero translated_main_fair rows used; ET slate_date joins; Nov 28-29 excluded; DNP excluded; read-only SQLite on data/odds_hist.db (URI mode=ro); no master.db/pm.db/snapshots.db touched; no live wiring, APIs, secrets, bets, git commit or push.

## 8. Artifacts

- Script: `research/freebuff_runs/fbq570_strat_inverse_steam_toxic_flow_maker_shield.py`
- Report: `research/freebuff_runs/fbq570_strat_inverse_steam_toxic_flow_maker_shield.md`
- Metrics: `research/freebuff_runs/fbq570_strat_inverse_steam_toxic_flow_maker_shield.json`
- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`
- Shared read-only inputs: `maker_fill_simulator.py`, `fbq404_work/shadow_sim.parquet`, `fs_parlay_legs.parquet`, `fs_nba_base.parquet`, `data/cbb/closing_lines.parquet`, `data/cbb/games.parquet`, `data/raw/nfl_games.csv`, `data/odds_hist.db` (URI mode=ro), `research/forward_tracker/results.jsonl`, `research/model_continuous/quote_time_log/log/`.
