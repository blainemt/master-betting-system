# FBQ-677: FBQ-623 Extension #5 - Exact NCAAB Game-Total Decomposition (Possessions x PPP + Intentional-Foul + OT Mixture FFT)

**Verdict: NO EDGE** - hist_matched=[]; F3 score vs Kalshi mid pass models=[]; F3 real-ask ROI pass models=[]; maker AS cut=False

Research only; zero live wiring; zero bets; no SQLite opened (only parquet/JSON/quote logs); read-only inputs.

## 1. Data, splits, and CoS-064 guardrail audit
- Global Dec-2026 `quote_time_log` coverage: 3,012,304 rows, 66,491 distinct legs/tickers, 24 ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00), 520 files. Results.jsonl: 31,540 rows, 31,153 binary outcomes, 22 ET dates.
- Full 15+ ET date / 23k+ leg Dec-2026 F3 coverage gate: **True**; KXNCAAMBTOTAL final panel: 6,552 settled tickers / 638 events / 638 games / 17 ET dates (main-line rows 650, alt rows 5902).
- Historical real-vig baseline = `closing_lines.parquet` de-vig over probability B1_market_close (one row/game; 19,189 games, 19,189 rows, half-line rate 0.988); integer lines excluded from market training/eval.
- CoS-064 guardrail 1: real-vig closing/consensus or real Kalshi asks only; NCAAB `fs_parlay_legs` audit = 68286 rows, price_source={'book_game_contract': 68286}, translated_main_fair rows used = **0** (global translated_main_fair exists only for NBA and is never used here).
- CoS-064 guardrail 2: ET slate dates via `start_utc -> America/New_York` for cbb games and `game_start_utc -> America/New_York` for quote logs; Nov 28-29 excluded from all historical train/test folds.
- CoS-064 guardrail 3 / RFQ: no multi-leg RFQ/combo or SGP claims; single-leg KXNCAAMBTOTAL only, zero nth-root smearing; DNP not applicable to game totals. Maker sim runs on `fbq404_work/shadow_sim.parquet` with 10 shadow dates (<15 required), so maker cannot qualify for EDGE/DEPLOYABLE_FIX.

## 2. Structural FFT decomposition (Possessions x 2PT/3PT/FT + close-game foul jump + OT mixture)
Per-team made 2PT, 3PT, FT counts are NB2 PMFs with means = expected team possessions x predicted component rate (OLS on strictly prior own rates + opponent prior defense), convolved exactly via discrete FFT; a logistic close-game intentional-foul jump mixture (J in 4..16 points) and an OT logistic probability x EM-fitted OT extra-points distribution convolve on the same grid.
Structural prior-mean diagnostic: FINAL residual-model training rows=16460; Platt slope on logit(p_fft) = +0.0082 (near zero), meaning the strictly-prior FFT mean is much noisier than the closing line; residual models therefore stay close to the market offset. The F3 Kalshi curve is ~17% under-dispersed in this diagnostic (ratio 0.827), but this structural FFT does not turn that into a significant OOS edge.

| Fold | Train games | Disp NB2 (r2/r3/rft) | mean lure w | mean jump | mean p_OT | OT extra mean/sd | NLL |
|---|---:|---|---:|---:|---:|---|---:|
| F1 | 6,122 | 173.0/42.8/9.7 | 0.111 | 6.31 | 0.055 | 16.23/5.63 | 26208.1 |
| F2 | 12,329 | 163.8/40.1/9.7 | 0.099 | 6.00 | 0.053 | 17.34/6.42 | 52736.6 |
| FINAL | 18,503 | 143.5/41.9/9.9 | 0.110 | 6.06 | 0.053 | 17.45/6.40 | 79383.8 |

### Historical OOS vs B1_market_close (clustered bootstrap B=2000, BH global q)

| Fold | Test season | Model | n | Brier model | Brier B1 | dBrier | CI_gid | CI_date | dLL | CI_gid | CI_date | p | q_BH | Pass |
|---|---|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---|
| F1 | 2024-25 | FFT_RAW | 5682 | 0.2606 | 0.2499 | +0.0107 | [+0.0079,+0.0135] | [+0.0078,+0.0135] | +0.0230 | [+0.0171,+0.0288] | [+0.0168,+0.0289] | 0 | 0 | False |
| F1 | 2024-25 | FFT_PLATT | 5682 | 0.2500 | 0.2499 | +0.0001 | [-0.0002,+0.0004] | [-0.0002,+0.0004] | +0.0003 | [-0.0003,+0.0009] | [-0.0003,+0.0009] | 0.778 | 1 | False |
| F1 | 2024-25 | FFT_RESID_CORE | 5682 | 0.2499 | 0.2499 | +0.0000 | [-0.0005,+0.0005] | [-0.0004,+0.0004] | +0.0001 | [-0.0009,+0.0011] | [-0.0008,+0.0009] | 1 | 1 | False |
| F1 | 2024-25 | FFT_RESID_STRUCT | 5682 | 0.2502 | 0.2499 | +0.0003 | [-0.0004,+0.0010] | [-0.0004,+0.0009] | +0.0006 | [-0.0008,+0.0020] | [-0.0008,+0.0018] | 0.768 | 1 | False |
| F1 | 2024-25 | FFT_RESID_CREATIVE | 5682 | 0.2502 | 0.2499 | +0.0003 | [-0.0005,+0.0012] | [-0.0006,+0.0012] | +0.0007 | [-0.0009,+0.0024] | [-0.0013,+0.0024] | 0.878 | 1 | False |
| F2 | 2025-26 | FFT_RAW | 5642 | 0.2625 | 0.2500 | +0.0125 | [+0.0097,+0.0155] | [+0.0097,+0.0154] | +0.0269 | [+0.0210,+0.0332] | [+0.0209,+0.0331] | 0 | 0 | False |
| F2 | 2025-26 | FFT_PLATT | 5642 | 0.2501 | 0.2500 | +0.0001 | [-0.0002,+0.0003] | [-0.0002,+0.0003] | +0.0001 | [-0.0003,+0.0006] | [-0.0003,+0.0006] | 1 | 1 | False |
| F2 | 2025-26 | FFT_RESID_CORE | 5642 | 0.2501 | 0.2500 | +0.0000 | [-0.0004,+0.0004] | [-0.0004,+0.0005] | +0.0001 | [-0.0008,+0.0009] | [-0.0007,+0.0009] | 1 | 1 | False |
| F2 | 2025-26 | FFT_RESID_STRUCT | 5642 | 0.2505 | 0.2500 | +0.0005 | [-0.0002,+0.0012] | [-0.0002,+0.0013] | +0.0010 | [-0.0004,+0.0025] | [-0.0005,+0.0025] | 0.308 | 0.7301 | False |
| F2 | 2025-26 | FFT_RESID_CREATIVE | 5642 | 0.2506 | 0.2500 | +0.0005 | [-0.0003,+0.0014] | [-0.0004,+0.0016] | +0.0011 | [-0.0006,+0.0027] | [-0.0009,+0.0031] | 0.372 | 0.7936 | False |

### Creative t2735u univariate walk-forward tests (offset = logit B1_market_close)

| Feature | F1 dBrier | F1 dLL | F1 p | F2 dBrier | F2 dLL | F2 p | Min p | Point-better folds (Brier+LL) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cr_close_ft | -0.0000 | -0.0001 | 1 | -0.0001 | -0.0003 | 0.658 | 0.658 | 2/2 |
| cr_close_fta | -0.0001 | -0.0001 | 1 | -0.0001 | -0.0003 | 0.868 | 0.868 | 2/2 |
| cr_3pa_pace | -0.0000 | -0.0000 | 0.1 | -0.0000 | -0.0001 | 1 | 0.1 | 2/2 |
| cr_3pt_diff | +0.0000 | +0.0001 | 0.784 | -0.0000 | -0.0000 | 0.394 | 0.394 | 1/2 |
| cr_ftrate_diff | +0.0000 | +0.0000 | 1 | -0.0000 | -0.0000 | 0.988 | 0.988 | 1/2 |
| cr_foul_asym | -0.0000 | -0.0000 | 1 | -0.0000 | -0.0000 | 1 | 1 | 2/2 |
| cr_bench_foul | +0.0002 | +0.0004 | 0.05 | -0.0000 | -0.0001 | 0.336 | 0.05 | 1/2 |
| cr_pace_var | -0.0000 | -0.0001 | 0.058 | +0.0001 | +0.0001 | 1 | 0.058 | 1/2 |
| cr_ot_close | +0.0000 | +0.0000 | 1 | +0.0000 | +0.0001 | 1 | 1 | 0/2 |
| cr_close_rate_close | -0.0001 | -0.0001 | 1 | -0.0001 | -0.0003 | 0.68 | 0.68 | 2/2 |
| cr_h1_share | +0.0000 | +0.0000 | 1 | +0.0000 | +0.0001 | 0.348 | 0.348 | 0/2 |
| cr_tov_3pa | -0.0001 | -0.0002 | 0.036 | -0.0001 | -0.0002 | 0.884 | 0.036 | 2/2 |
| cr_oreb_pace | +0.0000 | +0.0000 | 0.828 | -0.0000 | -0.0000 | 0.876 | 0.828 | 1/2 |
| cr_rest_ft | -0.0003 | -0.0006 | 0.142 | +0.0000 | +0.0000 | 1 | 0.142 | 1/2 |

## 3. F3 Dec-2026 KXNCAAMBTOTAL coverage, mapping, and Kalshi dispersion
- Quote panel funnel: filtered rows 42,115; total pivot 11,075 tickers / 675 events / 17 dates; with finalized result 6,769; after spread<=0.05 both sides 6,552 rows / 638 events / 17 dates; mapped events 638, mapped gids 638, fuzzy resolved events 118, unmatched events 0.
- Outcome agreement y_yes vs (game_total > line): 1.00000 (6,552/6,552); spread coverage 1.000; game features missing 0.0000; line range 103.5..205.5.
- Kalshi under-dispersion diagnostic: median implied margin SD from logit(mid) vs line = 16.04 vs realized total SD = 19.39 (ratio 0.827; 627 events with >=4 lines).

### F3 score vs Kalshi mid (all settled tickers and main line; B=2000 clustered bootstrap; BH global q)

| Subset | Model | n | Brier model | Brier mid | dBrier | CI_gid | CI_date | dLL | CI_gid | CI_date | p | q_BH | E-value | Pass |
|---|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| all | FFT_RAW | 6552 | 0.1369 | 0.1273 | +0.0095 | [+0.0056,+0.0135] | [+0.0047,+0.0132] | +0.0267 | [+0.0137,+0.0399] | [+0.0108,+0.0386] | 0 | 0 | 0.000203 | False |
| main | FFT_RAW | 650 | 0.2261 | 0.2130 | +0.0131 | [+0.0053,+0.0204] | [+0.0054,+0.0195] | +0.0301 | [+0.0125,+0.0469] | [+0.0124,+0.0450] | 0.002 | 0.0128 | 0.0817 | False |
| all | FFT_PLATT | 6552 | 0.2447 | 0.1273 | +0.1174 | [+0.1075,+0.1266] | [+0.1083,+0.1252] | +0.2691 | [+0.2431,+0.2946] | [+0.2440,+0.2898] | 0 | 0 | 6.48e-36 | False |
| main | FFT_PLATT | 650 | 0.2487 | 0.2130 | +0.0357 | [+0.0242,+0.0465] | [+0.0259,+0.0431] | +0.0752 | [+0.0506,+0.0980] | [+0.0541,+0.0908] | 0 | 0 | 0.0124 | False |
| all | FFT_RESID_CORE | 6552 | 0.1273 | 0.1273 | -0.0000 | [-0.0004,+0.0003] | [-0.0003,+0.0002] | -0.0002 | [-0.0014,+0.0010] | [-0.0012,+0.0007] | 1 | 1 | 1.02 | False |
| main | FFT_RESID_CORE | 650 | 0.2134 | 0.2130 | +0.0005 | [-0.0005,+0.0014] | [-0.0006,+0.0013] | +0.0012 | [-0.0009,+0.0033] | [-0.0011,+0.0031] | 0.684 | 1 | 0.865 | False |
| all | FFT_RESID_STRUCT | 6552 | 0.1277 | 0.1273 | +0.0004 | [-0.0001,+0.0009] | [-0.0002,+0.0008] | +0.0010 | [-0.0006,+0.0026] | [-0.0008,+0.0024] | 0.496 | 0.9619 | 0.375 | False |
| main | FFT_RESID_STRUCT | 650 | 0.2146 | 0.2130 | +0.0016 | [+0.0002,+0.0030] | [+0.0000,+0.0028] | +0.0037 | [+0.0005,+0.0067] | [+0.0001,+0.0063] | 0.06 | 0.2021 | 0.631 | False |
| all | FFT_RESID_CREATIVE | 6552 | 0.1277 | 0.1273 | +0.0004 | [-0.0002,+0.0009] | [-0.0002,+0.0008] | +0.0010 | [-0.0007,+0.0026] | [-0.0007,+0.0023] | 0.464 | 0.928 | 0.367 | False |
| main | FFT_RESID_CREATIVE | 650 | 0.2140 | 0.2130 | +0.0011 | [-0.0005,+0.0026] | [-0.0005,+0.0023] | +0.0024 | [-0.0011,+0.0058] | [-0.0011,+0.0052] | 0.308 | 0.7301 | 0.719 | False |
| all | FFT_RESID_PBP | 6552 | 0.1327 | 0.1273 | +0.0053 | [+0.0023,+0.0082] | [+0.0023,+0.0084] | +0.0165 | [+0.0068,+0.0256] | [+0.0076,+0.0258] | 0 | 0 | 0.0035 | False |
| main | FFT_RESID_PBP | 650 | 0.2206 | 0.2130 | +0.0076 | [+0.0001,+0.0153] | [-0.0004,+0.0156] | +0.0198 | [+0.0025,+0.0384] | [+0.0025,+0.0369] | 0.094 | 0.3008 | 0.154 | False |

### F3 real-ask taker ROI (spread<=0.05, exact ceil 7% taker fee, edge>1c, 15+ ET dates gate)

| Subset | Model | Trades | Dates | Yes share | Win rate | Avg edge | Avg price | ROI | CI_gid | CI_date | p | q_BH | E-value | n_dates>=15 | Pass |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|
| all | FFT_RAW | 3917 | 17 | 0.76 | 0.216 | 0.081 | 0.225 | -0.1156 | [-0.2009,-0.0290] | [-0.1899,+0.0017] | 0.055 | 0.2021 | 3.84e-22 | True | False |
| main | FFT_RAW | 402 | 17 | 0.86 | 0.475 | 0.077 | 0.482 | -0.0873 | [-0.1745,-0.0013] | [-0.1684,+0.0026] | 0.06 | 0.2021 | 0.00822 | True | False |
| all | FFT_PLATT | 6393 | 17 | 0.45 | 0.156 | 0.305 | 0.171 | -0.1702 | [-0.2476,-0.0896] | [-0.2295,-0.1080] | 0 | 0 | 3.18e-40 | True | False |
| main | FFT_PLATT | 533 | 17 | 0.35 | 0.295 | 0.134 | 0.333 | -0.1867 | [-0.2884,-0.0750] | [-0.2794,-0.0890] | 0 | 0 | 0.000361 | True | False |
| all | FFT_RESID_CORE | 0 | 0 | NA | NA | NA | NA | NA | [NA,NA] | [NA,NA] | NA | NA | NA | False | False |
| main | FFT_RESID_CORE | 0 | 0 | NA | NA | NA | NA | NA | [NA,NA] | [NA,NA] | NA | NA | NA | False | False |
| all | FFT_RESID_STRUCT | 22 | 9 | 0.77 | 0.045 | 0.017 | 0.258 | -0.8374 | [-1.0000,-0.5074] | [-1.0000,-0.5542] | 0 | 0 | 0.0958 | False | False |
| main | FFT_RESID_STRUCT | 7 | 5 | 0.86 | 0.143 | 0.021 | 0.331 | -0.6016 | [-1.0000,-0.0066] | [-1.0000,-0.1713] | 0.043 | 0.1966 | 0.364 | False | False |
| all | FFT_RESID_CREATIVE | 58 | 11 | 0.67 | 0.190 | 0.019 | 0.344 | -0.4905 | [-0.8247,-0.0393] | [-0.8418,-0.0765] | 0.037 | 0.1822 | 0.043 | False | False |
| main | FFT_RESID_CREATIVE | 16 | 9 | 0.75 | 0.312 | 0.018 | 0.429 | -0.3261 | [-0.7510,+0.1646] | [-0.7959,+0.2481] | 0.237 | 0.632 | 0.32 | False | False |
| all | FFT_RESID_PBP | 2453 | 17 | 0.54 | 0.244 | 0.063 | 0.263 | -0.1465 | [-0.2388,-0.0501] | [-0.2339,-0.0753] | 0.004 | 0.02327 | 1.36e-16 | True | False |
| main | FFT_RESID_PBP | 373 | 17 | 0.53 | 0.469 | 0.075 | 0.460 | -0.0557 | [-0.1476,+0.0359] | [-0.1546,+0.0350] | 0.237 | 0.632 | 0.0302 | True | False |

## 4. Maker fill-conditional simulation (shadow_sim.parquet, B=2000)
- shadow_sim covers 10 dates (<15 required); maker gate cannot qualify; rows=1758, games=270, dates=10.

| Cell | n | n_fill | Fill rate | y_all | y_fill | AS (y_fill-y_all) | ROI fill | CI_gid | CI_date | p | q_BH | n_dates>=15 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|
| KXNCAAMBTOTAL|yes|bid | 871 | 94 | 0.108 | 0.475 | +0.596 | +0.120 | +0.1417 | [-0.1245,+0.3752] | [-0.1466,+0.4428] | 0.2589 | 0.6627 | False |
| KXNCAAMBTOTAL|yes|bid1c | 871 | 161 | 0.185 | 0.475 | +0.534 | +0.059 | +0.0651 | [-0.1292,+0.2589] | [-0.2039,+0.3347] | 0.5287 | 0.9953 | False |
| KXNCAAMBTOTAL|no|bid | 887 | 112 | 0.126 | 0.545 | +0.375 | -0.170 | -0.1489 | [-0.3799,+0.0817] | [-0.3233,+0.1270] | 1 | 1 | False |
| KXNCAAMBTOTAL|no|bid1c | 887 | 219 | 0.247 | 0.545 | +0.406 | -0.138 | -0.1059 | [-0.2640,+0.0645] | [-0.2726,+0.0992] | 1 | 1 | False |

## 5. Frozen evaluator + blind recompute (primary F3 predictions)
- Primary model: `FFT_RESID_CORE` (lowest F3 all-ticker Brier among tested models). Temp prediction CSV + eval JSON + claimed JSON deleted after verification: True.
- frozen_evaluator ran=True returncode=0; blind_recompute ran=True returncode=0. Frozen variant was recorded with status=discard (verification-only proxy at mid prices, not an EDGE claim).
- blind_recompute parsed: result=`PROMOTE_OK`, reproduction_ok=True, brier_skill_vs_market=+0.000157, n_recomputed=6552; claimed metrics all matched within tol (blocks=[]). Note: blind_recompute's mechanical promotion_edge flag (brier_skill_vs_market > 0) is a point-estimate reproduction check only; it does not override the pre-registered clustered-CI/BH gates, which fail -> NO EDGE.

## 6. Multiplicity, gates, and verdict
- Formal cells with finite p: 66; global BH and Holm applied across all formal cells; family-level BH also stored in JSON.
- Historical matched models beating B1_market_close on both F1 & F2 (Brier + log-loss, both clustered CIs <0, q_BH<=0.05): [] (F1 pass []; F2 pass []).
- F3 score vs Kalshi mid pass models: [] (pass cells 0); F3 real-ask ROI pass models: [] (pass cells 0); maker AS cut: False.
- Gate result: **NO EDGE** - hist_matched=[]; F3 score vs Kalshi mid pass models=[]; F3 real-ask ROI pass models=[]; maker AS cut=False. Pass-178 rule note: 0 models beat Kalshi mid on F3 score; Pass 178 rule -> NO EDGE.
- E-values (anytime-valid mixture diagnostics): F3 score rows include e_value_brier and traded F3 ROI rows include e_value_roi in JSON; no e-value alone is used to overturn the pre-registered BH/clustered-CI gate.

## 7. What we checked / limitations / next hypothesis
- Checked: zero gid overlap between train/test seasons; ET dates; Nov 28-29 excluded; real-vig B1_market_close de-vig audit; full global quote_time_log coverage; outcome agreement between results.jsonl and game scores; real Kalshi asks with spread<=0.05 and exact ceil fees; maker fill-conditional AS simulation.
- Limitations: historical F1/F2 have no Kalshi mid series locally, so F1/F2 head-to-head is strictly vs real-vig B1_market_close and F3 is strictly vs Kalshi mid; F3 quote panel uses nearest-to-T-30 snapshot within 5..240 minutes; closing spread is used as the historical close-game proxy because historical pregame Kalshi spreads are unavailable; PBP creative variant is trained only on Nov-2026 games (PBP history starts Nov-2026); shadow maker sim has only 10 dates (<15) so maker is diagnostic only.
- Next hypothesis: if F3 under-dispersion remains, test a direct Kalshi mid dispersion calibration (slope/scale residual model on all lines) with pre-registered WF folds and cross-market spread features, and extend PBP history before promoting any PBP-based residual model.

## Artifacts
- Script: `research/freebuff_runs/fbq677_decomp_ncaab_total_possessions_x_ppp_foul_extension_fft.py`
- Report: `research/freebuff_runs/fbq677_decomp_ncaab_total_possessions_x_ppp_foul_extension_fft.md`
- Metrics: `research/freebuff_runs/fbq677_decomp_ncaab_total_possessions_x_ppp_foul_extension_fft.json`
- MASTER_FINDINGS append: `research/freebuff_runs/MASTER_FINDINGS.md` (5-line verified summary)
