# FBQ-691 — NHL F3 Hidden Locks: Causal PP1-Quarterback Defenseman TOI Share x Opponent PK xGA/60 & Minor-Penalty Rate (KXNHLPTS/KXNHLSOG)

- Study: **FBQ-691**; generated: 2026-12-26 06:05:28.518352-05:00; seed: 6912026; bootstrap B: 2000.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- Study question: causal PP1 quarterback defenseman TOI share x opponent PK weakness (xGA/60 per minor penalty / penalty rate) on 35-70c YES hidden locks in KXNHLPTS/KXNHLSOG, strictly vs B1_market_close (F1/F2) and Kalshi mid (F3).

## 1. Method
- **Causal PP1-D QB definition (strictly prior):** `pos_D==1`; within each team-game, rank defensemen by prior 10-game PP TOI share (`pp_share_prior`); `pp1d_qb` = top-1 D on team with `pp_share_prior >= 0.30`; training-fold/season `q_pp_d60` = 60th percentile of D `pp_share_prior` (2023-24..2025-26). Features: `pp1d_share=pos_D*pp_share_prior`, `pp1d_toi`, `pp1d_toi_frac`, `pp1d_rel_team`, `pp1d_drank`, `pp1d_qb`, plus opponent `opp_pens_prior10`, `opp_pk_xga_prior10 = opp_ppg_against_prior10 / clip(opp_pens_prior10,0.5)` normalized and 16 composite interactions (e.g. `pp1d_x_opp_pen`, `pp1d_x_opp_pk_xga`, `pp1d_x_opp_pen_pk`, `pp1d_toi_x_opp_pen`, `d_assist_x_pp1d_opp_pen`, `d_point_x_pp1d_opp_pk`, `d_sog_x_pp1d_opp_pen_pk`, `pp1d_pace_weak`).
- **Exact discrete decomposition:** latent Hurdle-Poisson FFT convolution (SOG = SOG_5v5 + SOG_PP1; PTS = G + A1 + A2 with A1:A2 = 60:40), Kmax=60, NFFT=256; component intensities conditioned on prior usage (5v5/PP TOI), PP1 usage, opponent penalty rate, opponent PK xGA/60, trailing-script score effects and PP conversion. Per-player 5v5/PP1 counts are latent (raw PBP/shifts offloaded), anchored to observable strictly-prior covariates and total outcomes.
- **Arms:** `EXACT_PMF` direct FFT probability; residual logistic over market logit (`M_CORE`, `M_PP1D_OPP`, `M_DEC`, `M_CREATIVE`, `M_FULL`) with standardized strictly-prior features; fitted on F1 train 2023-24, F2 train 2023-24..2024-25, F3 train 2023-24..2025-26. F1/F2: vs **B1_market_close** (real-vig multi-book consensus in `fs_nhl_contracts_features`: over/under decimal includes vig, `market_p` de-vig fair, books>=2). F3: vs real Kalshi **mid** (`(yes_bid+yes_ask)/2`) and net-fee real-ask taker ROI from `quote_time_log` + `results.jsonl`, spread<=0.05 both sides, exact ceil taker fees, DNP/unmatched excluded.
- **Multiplicity:** all formal tests use gid- and ET slate_date-clustered B=2000 bootstrap, BH q<=0.05 (primary) and Holm; clustered CI must exclude 0 in both cluster dimensions.

## 2. Data & coverage
- Historical F1/F2 real-vig YES contracts (2023-24..2025-26): **9,444** rows after filters; bands={'35_70': 7971, 'other': 1473}; by season/stat/band=`{"2023-24|points": {"n": 2184, "35_70": 1404}, "2023-24|sog": {"n": 1644, "35_70": 1520}, "2024-25|points": {"n": 1416, "35_70": 1239}, "2024-25|sog": {"n": 1329, "35_70": 1257}, "2025-26|points": {"n": 1470, "35_70": 1262}, "2025-26|sog": {"n": 1401, "35_70": 1289}}`.
- Historical filters: Nov 28-29 excluded=100, books<2 excluded=600, ask/vig/fair excluded=5; `translated_main_fair` rows used = **0** (banned synthetic-ask); ask is real-vig book decimal odds, fair is de-vigged `market_p`.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): global joined Dec rows=1,350,889, ticker-sides=61,885, ET dates=20 (2026-12-03..2026-12-25); results Dec rows=31,153, tickers=31,153, ET dates=24; global F3 coverage gate=True.
- **KXNHLSOG has zero quotes/results in Dec-2026 F3 store** (series audit `{"KXNHLPTS": {"rows": 65236, "tickers": 2123}}`; NHL quote series `{"KXNHLPTS": {"rows": 161574, "tickers": 5356}, "KXNHLTOTAL": {"rows": 93654, "tickers": 1296}, "KXNHLSPREAD": {"rows": 41624, "tickers": 576}, "KXNHLGAME": {"rows": 20812, "tickers": 288}}`); F3 is structurally **KXNHLPTS-only** (SOG hypothesis cannot be tested in F3, disclosed).
- F3 KXNHLPTS YES legs: paired tickers=2120, box-matched=2060, DNP/unmatched excluded=60, box-vs-result agreement=0.9995, legs after ask/spread=2,060 over **14 ET dates**; bands={'other': 1921, '35_70': 139}. KXNHLPTS has **14 settled ET dates (<15)**, so per-cell EDGE 15-date gate cannot be met.
- F3 exact ceil taker fee, DNP/unmatched excluded, spread<=0.05 both sides; maker check uses `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded, never opened). League PBP PP-shot-share audit (2026-27): `{"path": "research/ideas/data_dig/clean/nhl_pbp_2026-10-07_2026-11-30.parquet", "available": true, "shot_on_goal_events": 18732, "five_v_five_events": 14540, "pp_events": 3144, "other_events": 1048, "five_v_five_share": 0.7762, "pp_share": 0.1678}`. `data/odds_hist.db` opened `?mode=ro` audit only: `{"path": "data/odds_hist.db", "opened_mode": "ro", "writes": 0, "available": true, "nhl_prop_rows": 64828, "nhl_books": 12, "nhl_min_commence_utc": "2023-10-10T21:38:00Z", "nhl_max_commence_utc": "2026-10-21T01:10:00Z", "nhl_markets": {"player_shots_on_goal": 41796, "player_points": 23032}}`.
- Feature coverage hist/f3: `{"hist": {"pp_share_prior": 1.0, "pp1d_qb": 1.0, "pp1d_drank": 1.0, "opp_pens_prior10": 1.0, "opp_pk_xga_prior10": 1.0, "team_pp_opps_prior10": 1.0, "trail_script": 1.0, "team_trail2_prior10": 1.0, "team_close_prior10": 1.0, "sog60_10": 0.9935, "pp_toi_prior": 1.0, "pp1d_x_opp_pen": 1.0, "pp1d_x_opp_pen_pk": 1.0}, "f3": {"pp_share_prior": 1.0, "pp1d_qb": 1.0, "pp1d_drank": 1.0, "opp_pens_prior10": 1.0, "opp_pk_xga_prior10": 1.0, "team_pp_opps_prior10": 1.0, "trail_script": 1.0, "team_trail2_prior10": 1.0, "team_close_prior10": 1.0, "sog60_10": 1.0, "pp_toi_prior": 1.0, "pp1d_x_opp_pen": 1.0, "pp1d_x_opp_pen_pk": 1.0}}`.

## 3. Decomposition model audit
- **F1|points**: n_train=14000.0, nll=0.8387, opt_ok=1.0, components=['pts_g', 'pts_a1', 'pts_a2'], component_mean={'pts_g': 0.177973, 'pts_a1': 0.183623, 'pts_a2': 0.112114}, total_mean=0.4737, implied_pp_share=-, implied_assist_share=0.6243, hurdle_pi_mean={'pts_g': 0.86157, 'pts_a1': 0.849084, 'pts_a2': 0.866316}, empirical_zero=0.6550, model_zero=0.6445.
- **F1|sog**: n_train=14000.0, nll=1.6017, opt_ok=1.0, components=['sog_5v5', 'sog_pp1'], component_mean={'sog_5v5': 1.474858, 'sog_pp1': 0.222316}, total_mean=1.6972, implied_pp_share=0.1310, implied_assist_share=-, hurdle_pi_mean={'sog_5v5': 0.415389, 'sog_pp1': 0.565319}, empirical_zero=0.2447, model_zero=0.2452.
- **F2|points**: n_train=14000.0, nll=0.8256, opt_ok=1.0, components=['pts_g', 'pts_a1', 'pts_a2'], component_mean={'pts_g': 0.1699, 'pts_a1': 0.172762, 'pts_a2': 0.112279}, total_mean=0.4549, implied_pp_share=-, implied_assist_share=0.6265, hurdle_pi_mean={'pts_g': 0.867011, 'pts_a1': 0.860064, 'pts_a2': 0.860523}, empirical_zero=0.6645, model_zero=0.6527.
- **F2|sog**: n_train=14000.0, nll=1.5839, opt_ok=1.0, components=['sog_5v5', 'sog_pp1'], component_mean={'sog_5v5': 1.3825, 'sog_pp1': 0.291621}, total_mean=1.6741, implied_pp_share=0.1742, implied_assist_share=-, hurdle_pi_mean={'sog_5v5': 0.409337, 'sog_pp1': 0.59983}, empirical_zero=0.2546, model_zero=0.2550.
- **F3|points**: n_train=14000.0, nll=0.8289, opt_ok=1.0, components=['pts_g', 'pts_a1', 'pts_a2'], component_mean={'pts_g': 0.174694, 'pts_a1': 0.156687, 'pts_a2': 0.1063}, total_mean=0.4377, implied_pp_share=-, implied_assist_share=0.6009, hurdle_pi_mean={'pts_g': 0.861888, 'pts_a1': 0.860272, 'pts_a2': 0.857396}, empirical_zero=0.6589, model_zero=0.6476.

## 4. F1/F2 OOS probability results (vs B1_market_close; delta>0 = model beats B1)
### F1
| Stat | Band | Model | n | Model Brier | Market Brier | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) |
|---|---|---|---:|---:|---:|---:|---|---:|---|
| ALL | ALL | EXACT_PMF | 2,745 | 0.2477 | 0.2445 | -0.00323 | [-0.0068, 0.0002] | -0.00722 | [-0.0144, -0.0006] |
| ALL | ALL | M_CORE | 2,745 | 0.2519 | 0.2445 | -0.00747 | [-0.0114, -0.0037] | -0.01591 | [-0.0243, -0.0083] |
| ALL | ALL | M_PP1D_OPP | 2,745 | 0.2512 | 0.2445 | -0.00668 | [-0.0103, -0.0033] | -0.01414 | [-0.0218, -0.0064] |
| ALL | ALL | M_DEC | 2,745 | 0.2525 | 0.2445 | -0.00799 | [-0.0117, -0.0041] | -0.01711 | [-0.0253, -0.0090] |
| ALL | ALL | M_CREATIVE | 2,745 | 0.2525 | 0.2445 | -0.00806 | [-0.0119, -0.0045] | -0.01719 | [-0.0251, -0.0096] |
| ALL | ALL | M_FULL | 2,745 | 0.2548 | 0.2445 | -0.01034 | [-0.0148, -0.0063] | -0.02253 | [-0.0312, -0.0134] |
| ALL | 35_70 | EXACT_PMF | 2,496 | 0.2486 | 0.2453 | -0.00334 | [-0.0065, -0.0002] | -0.00750 | [-0.0144, -0.0009] |
| ALL | 35_70 | M_PP1D_OPP | 2,496 | 0.2517 | 0.2453 | -0.00646 | [-0.0100, -0.0031] | -0.01353 | [-0.0208, -0.0063] |
| ALL | 35_70 | M_DEC | 2,496 | 0.2532 | 0.2453 | -0.00795 | [-0.0120, -0.0040] | -0.01676 | [-0.0251, -0.0089] |
| ALL | 35_70 | M_FULL | 2,496 | 0.2555 | 0.2453 | -0.01025 | [-0.0147, -0.0061] | -0.02215 | [-0.0317, -0.0131] |
| points | ALL | EXACT_PMF | 1,416 | 0.2456 | 0.2438 | -0.00179 | [-0.0058, 0.0025] | -0.00428 | [-0.0130, 0.0044] |
| points | ALL | M_CORE | 1,416 | 0.2526 | 0.2438 | -0.00886 | [-0.0151, -0.0028] | -0.01931 | [-0.0332, -0.0071] |
| points | ALL | M_PP1D_OPP | 1,416 | 0.2523 | 0.2438 | -0.00849 | [-0.0148, -0.0025] | -0.01808 | [-0.0314, -0.0053] |
| points | ALL | M_DEC | 1,416 | 0.2534 | 0.2438 | -0.00962 | [-0.0161, -0.0033] | -0.02097 | [-0.0350, -0.0082] |
| points | ALL | M_CREATIVE | 1,416 | 0.2531 | 0.2438 | -0.00927 | [-0.0151, -0.0032] | -0.02006 | [-0.0332, -0.0070] |
| points | ALL | M_FULL | 1,416 | 0.2512 | 0.2438 | -0.00745 | [-0.0131, -0.0021] | -0.01624 | [-0.0286, -0.0045] |
| points | 35_70 | EXACT_PMF | 1,239 | 0.2471 | 0.2453 | -0.00179 | [-0.0061, 0.0026] | -0.00432 | [-0.0136, 0.0055] |
| points | 35_70 | M_PP1D_OPP | 1,239 | 0.2539 | 0.2453 | -0.00859 | [-0.0152, -0.0026] | -0.01803 | [-0.0315, -0.0059] |
| points | 35_70 | M_DEC | 1,239 | 0.2551 | 0.2453 | -0.00985 | [-0.0166, -0.0036] | -0.02098 | [-0.0353, -0.0080] |
| points | 35_70 | M_FULL | 1,239 | 0.2532 | 0.2453 | -0.00794 | [-0.0140, -0.0021] | -0.01707 | [-0.0288, -0.0059] |
| sog | ALL | EXACT_PMF | 1,329 | 0.2500 | 0.2452 | -0.00476 | [-0.0095, -0.0004] | -0.01036 | [-0.0198, -0.0012] |
| sog | ALL | M_CORE | 1,329 | 0.2512 | 0.2452 | -0.00599 | [-0.0090, -0.0028] | -0.01229 | [-0.0188, -0.0063] |
| sog | ALL | M_PP1D_OPP | 1,329 | 0.2500 | 0.2452 | -0.00476 | [-0.0072, -0.0024] | -0.00995 | [-0.0151, -0.0049] |
| sog | ALL | M_DEC | 1,329 | 0.2514 | 0.2452 | -0.00625 | [-0.0095, -0.0029] | -0.01300 | [-0.0200, -0.0065] |
| sog | ALL | M_CREATIVE | 1,329 | 0.2520 | 0.2452 | -0.00677 | [-0.0100, -0.0037] | -0.01412 | [-0.0206, -0.0071] |
| sog | ALL | M_FULL | 1,329 | 0.2586 | 0.2452 | -0.01342 | [-0.0189, -0.0078] | -0.02924 | [-0.0414, -0.0171] |
| sog | 35_70 | EXACT_PMF | 1,257 | 0.2501 | 0.2453 | -0.00487 | [-0.0096, -0.0004] | -0.01064 | [-0.0201, -0.0013] |
| sog | 35_70 | M_PP1D_OPP | 1,257 | 0.2496 | 0.2453 | -0.00435 | [-0.0067, -0.0021] | -0.00908 | [-0.0139, -0.0041] |
| sog | 35_70 | M_DEC | 1,257 | 0.2513 | 0.2453 | -0.00608 | [-0.0095, -0.0028] | -0.01259 | [-0.0196, -0.0058] |
| sog | 35_70 | M_FULL | 1,257 | 0.2578 | 0.2453 | -0.01252 | [-0.0182, -0.0067] | -0.02716 | [-0.0395, -0.0149] |

### F2
| Stat | Band | Model | n | Model Brier | Market Brier | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) |
|---|---|---|---:|---:|---:|---:|---|---:|---|
| ALL | ALL | EXACT_PMF | 2,871 | 0.2492 | 0.2433 | -0.00591 | [-0.0084, -0.0032] | -0.01244 | [-0.0183, -0.0066] |
| ALL | ALL | M_CORE | 2,871 | 0.2463 | 0.2433 | -0.00292 | [-0.0048, -0.0011] | -0.00609 | [-0.0100, -0.0022] |
| ALL | ALL | M_PP1D_OPP | 2,871 | 0.2459 | 0.2433 | -0.00259 | [-0.0043, -0.0008] | -0.00554 | [-0.0093, -0.0018] |
| ALL | ALL | M_DEC | 2,871 | 0.2468 | 0.2433 | -0.00347 | [-0.0056, -0.0012] | -0.00725 | [-0.0119, -0.0024] |
| ALL | ALL | M_CREATIVE | 2,871 | 0.2462 | 0.2433 | -0.00286 | [-0.0050, -0.0008] | -0.00600 | [-0.0104, -0.0016] |
| ALL | ALL | M_FULL | 2,871 | 0.2500 | 0.2433 | -0.00662 | [-0.0102, -0.0030] | -0.01396 | [-0.0211, -0.0065] |
| ALL | 35_70 | EXACT_PMF | 2,551 | 0.2484 | 0.2424 | -0.00592 | [-0.0089, -0.0030] | -0.01239 | [-0.0184, -0.0060] |
| ALL | 35_70 | M_PP1D_OPP | 2,551 | 0.2443 | 0.2424 | -0.00190 | [-0.0037, -0.0001] | -0.00396 | [-0.0077, -0.0001] |
| ALL | 35_70 | M_DEC | 2,551 | 0.2455 | 0.2424 | -0.00308 | [-0.0055, -0.0008] | -0.00639 | [-0.0112, -0.0015] |
| ALL | 35_70 | M_FULL | 2,551 | 0.2485 | 0.2424 | -0.00611 | [-0.0097, -0.0025] | -0.01272 | [-0.0205, -0.0051] |
| points | ALL | EXACT_PMF | 1,470 | 0.2467 | 0.2419 | -0.00473 | [-0.0085, -0.0011] | -0.00987 | [-0.0188, -0.0015] |
| points | ALL | M_CORE | 1,470 | 0.2461 | 0.2419 | -0.00413 | [-0.0070, -0.0012] | -0.00862 | [-0.0147, -0.0022] |
| points | ALL | M_PP1D_OPP | 1,470 | 0.2474 | 0.2419 | -0.00547 | [-0.0087, -0.0020] | -0.01163 | [-0.0187, -0.0050] |
| points | ALL | M_DEC | 1,470 | 0.2467 | 0.2419 | -0.00479 | [-0.0081, -0.0014] | -0.00999 | [-0.0172, -0.0030] |
| points | ALL | M_CREATIVE | 1,470 | 0.2462 | 0.2419 | -0.00426 | [-0.0077, -0.0010] | -0.00893 | [-0.0156, -0.0017] |
| points | ALL | M_FULL | 1,470 | 0.2512 | 0.2419 | -0.00929 | [-0.0144, -0.0041] | -0.01949 | [-0.0306, -0.0092] |
| points | 35_70 | EXACT_PMF | 1,262 | 0.2453 | 0.2397 | -0.00569 | [-0.0095, -0.0017] | -0.01189 | [-0.0202, -0.0031] |
| points | 35_70 | M_PP1D_OPP | 1,262 | 0.2442 | 0.2397 | -0.00456 | [-0.0078, -0.0012] | -0.00945 | [-0.0162, -0.0021] |
| points | 35_70 | M_DEC | 1,262 | 0.2438 | 0.2397 | -0.00413 | [-0.0076, -0.0005] | -0.00849 | [-0.0162, -0.0012] |
| points | 35_70 | M_FULL | 1,262 | 0.2483 | 0.2397 | -0.00865 | [-0.0141, -0.0034] | -0.01778 | [-0.0288, -0.0063] |
| sog | ALL | EXACT_PMF | 1,401 | 0.2520 | 0.2448 | -0.00714 | [-0.0113, -0.0033] | -0.01514 | [-0.0238, -0.0065] |
| sog | ALL | M_CORE | 1,401 | 0.2465 | 0.2448 | -0.00166 | [-0.0040, 0.0006] | -0.00344 | [-0.0083, 0.0012] |
| sog | ALL | M_PP1D_OPP | 1,401 | 0.2444 | 0.2448 | 0.00043 | [-0.0013, 0.0022] | 0.00085 | [-0.0027, 0.0043] |
| sog | ALL | M_DEC | 1,401 | 0.2469 | 0.2448 | -0.00209 | [-0.0049, 0.0008] | -0.00437 | [-0.0103, 0.0014] |
| sog | ALL | M_CREATIVE | 1,401 | 0.2462 | 0.2448 | -0.00139 | [-0.0039, 0.0014] | -0.00293 | [-0.0083, 0.0029] |
| sog | ALL | M_FULL | 1,401 | 0.2486 | 0.2448 | -0.00382 | [-0.0078, 0.0001] | -0.00815 | [-0.0161, -0.0002] |
| sog | 35_70 | EXACT_PMF | 1,289 | 0.2513 | 0.2452 | -0.00615 | [-0.0106, -0.0019] | -0.01289 | [-0.0219, -0.0045] |
| sog | 35_70 | M_PP1D_OPP | 1,289 | 0.2444 | 0.2452 | 0.00071 | [-0.0011, 0.0026] | 0.00141 | [-0.0023, 0.0050] |
| sog | 35_70 | M_DEC | 1,289 | 0.2472 | 0.2452 | -0.00206 | [-0.0048, 0.0008] | -0.00433 | [-0.0100, 0.0017] |
| sog | 35_70 | M_FULL | 1,289 | 0.2488 | 0.2452 | -0.00363 | [-0.0077, 0.0004] | -0.00777 | [-0.0153, 0.0003] |

### 4b. Targeted PP1-D QB x opponent-penalty/PK cells (35-70 band, 35-70 contract rows)
| Fold | Stat | Cell | Model | n | hit | Model Brier | Market Brier | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|
| F1 | points | PP1D_QB | M_PP1D_OPP | 157 | 0.4268 | 0.2675 | 0.2483 | -0.01926 | [-0.0325, -0.0052] | -0.04023 | [-0.0703, -0.0112] |
| F1 | points | PP1D_QB | M_FULL | 157 | 0.4268 | 0.2692 | 0.2483 | -0.02089 | [-0.0377, -0.0039] | -0.04432 | [-0.0800, -0.0091] |
| F1 | points | PP1D_QB_OPP_PEN | M_PP1D_OPP | 66 | 0.4394 | 0.2560 | 0.2402 | -0.01578 | [-0.0386, 0.0054] | -0.03325 | [-0.0764, 0.0121] |
| F1 | points | PP1D_QB_OPP_PEN | M_FULL | 66 | 0.4394 | 0.2597 | 0.2402 | -0.01949 | [-0.0449, 0.0069] | -0.04153 | [-0.1016, 0.0155] |
| F1 | points | PP1D_QB_OPP_PKWEAK | M_PP1D_OPP | 79 | 0.4051 | 0.2627 | 0.2454 | -0.01730 | [-0.0329, -0.0016] | -0.03598 | [-0.0671, -0.0047] |
| F1 | points | PP1D_QB_OPP_PKWEAK | M_FULL | 79 | 0.4051 | 0.2721 | 0.2454 | -0.02663 | [-0.0487, -0.0047] | -0.05611 | [-0.1048, -0.0107] |
| F1 | points | PP1D_QB_OPP_BOTH | M_PP1D_OPP | 29 | 0.4138 | 0.2329 | 0.2273 | -0.00563 | [-0.0291, 0.0182] | -0.01174 | [-0.0593, 0.0363] |
| F1 | points | PP1D_QB_OPP_BOTH | M_FULL | 29 | 0.4138 | 0.2339 | 0.2273 | -0.00658 | [-0.0365, 0.0261] | -0.01305 | [-0.0765, 0.0507] |
- F1 points cell coverage: `{"PP1D_QB": {"band_n": 157, "gids": 92, "hit": 0.426752}, "PP1D_QB_OPP_PEN": {"band_n": 66, "gids": 52, "hit": 0.439394}, "PP1D_QB_OPP_PKWEAK": {"band_n": 79, "gids": 58, "hit": 0.405063}, "PP1D_QB_OPP_BOTH": {"band_n": 29, "gids": 27, "hit": 0.413793}}`
| F1 | sog | PP1D_QB | M_PP1D_OPP | 149 | 0.5101 | 0.2560 | 0.2408 | -0.01527 | [-0.0251, -0.0060] | -0.03160 | [-0.0516, -0.0125] |
| F1 | sog | PP1D_QB | M_FULL | 149 | 0.5101 | 0.2759 | 0.2408 | -0.03511 | [-0.0569, -0.0145] | -0.07633 | [-0.1237, -0.0322] |
| F1 | sog | PP1D_QB_OPP_PEN | M_PP1D_OPP | 57 | 0.5439 | 0.2490 | 0.2428 | -0.00618 | [-0.0217, 0.0090] | -0.01227 | [-0.0435, 0.0191] |
| F1 | sog | PP1D_QB_OPP_PEN | M_FULL | 57 | 0.5439 | 0.2570 | 0.2428 | -0.01417 | [-0.0476, 0.0191] | -0.03305 | [-0.1060, 0.0429] |
| F1 | sog | PP1D_QB_OPP_PKWEAK | M_PP1D_OPP | 77 | 0.5325 | 0.2624 | 0.2382 | -0.02413 | [-0.0383, -0.0104] | -0.04995 | [-0.0789, -0.0208] |
| F1 | sog | PP1D_QB_OPP_PKWEAK | M_FULL | 77 | 0.5325 | 0.2777 | 0.2382 | -0.03949 | [-0.0670, -0.0114] | -0.08691 | [-0.1506, -0.0250] |
| F1 | sog | PP1D_QB_OPP_BOTH | M_PP1D_OPP | 25 | 0.5600 | 0.2493 | 0.2219 | -0.02746 | [-0.0514, -0.0047] | -0.05539 | [-0.1030, -0.0081] |
| F1 | sog | PP1D_QB_OPP_BOTH | M_FULL | 25 | 0.5600 | 0.2484 | 0.2219 | -0.02652 | [-0.0756, 0.0183] | -0.06521 | [-0.1803, 0.0362] |
- F1 sog cell coverage: `{"PP1D_QB": {"band_n": 149, "gids": 90, "hit": 0.510067}, "PP1D_QB_OPP_PEN": {"band_n": 57, "gids": 44, "hit": 0.54386}, "PP1D_QB_OPP_PKWEAK": {"band_n": 77, "gids": 55, "hit": 0.532468}, "PP1D_QB_OPP_BOTH": {"band_n": 25, "gids": 22, "hit": 0.56}}`
| F2 | points | PP1D_QB | M_PP1D_OPP | 148 | 0.4527 | 0.2449 | 0.2419 | -0.00303 | [-0.0118, 0.0054] | -0.00597 | [-0.0239, 0.0120] |
| F2 | points | PP1D_QB | M_FULL | 148 | 0.4527 | 0.2488 | 0.2419 | -0.00686 | [-0.0224, 0.0087] | -0.01361 | [-0.0459, 0.0175] |
| F2 | points | PP1D_QB_OPP_PEN | M_PP1D_OPP | 71 | 0.4930 | 0.2461 | 0.2434 | -0.00275 | [-0.0118, 0.0065] | -0.00586 | [-0.0247, 0.0128] |
| F2 | points | PP1D_QB_OPP_PEN | M_FULL | 71 | 0.4930 | 0.2585 | 0.2434 | -0.01510 | [-0.0362, 0.0053] | -0.03179 | [-0.0782, 0.0077] |
| F2 | points | PP1D_QB_OPP_PKWEAK | M_PP1D_OPP | 67 | 0.4627 | 0.2455 | 0.2427 | -0.00277 | [-0.0154, 0.0112] | -0.00545 | [-0.0312, 0.0227] |
| F2 | points | PP1D_QB_OPP_PKWEAK | M_FULL | 67 | 0.4627 | 0.2457 | 0.2427 | -0.00301 | [-0.0266, 0.0203] | -0.00579 | [-0.0554, 0.0454] |
| F2 | points | PP1D_QB_OPP_BOTH | M_PP1D_OPP | 27 | 0.5185 | 0.2576 | 0.2552 | -0.00244 | [-0.0185, 0.0147] | -0.00526 | [-0.0384, 0.0292] |
| F2 | points | PP1D_QB_OPP_BOTH | M_FULL | 27 | 0.5185 | 0.2653 | 0.2552 | -0.01009 | [-0.0519, 0.0266] | -0.02195 | [-0.1027, 0.0532] |
- F2 points cell coverage: `{"PP1D_QB": {"band_n": 148, "gids": 87, "hit": 0.452703}, "PP1D_QB_OPP_PEN": {"band_n": 71, "gids": 57, "hit": 0.492958}, "PP1D_QB_OPP_PKWEAK": {"band_n": 67, "gids": 56, "hit": 0.462687}, "PP1D_QB_OPP_BOTH": {"band_n": 27, "gids": 24, "hit": 0.518519}}`
| F2 | sog | PP1D_QB | M_PP1D_OPP | 149 | 0.4631 | 0.2368 | 0.2389 | 0.00206 | [-0.0038, 0.0083] | 0.00428 | [-0.0086, 0.0157] |
| F2 | sog | PP1D_QB | M_FULL | 149 | 0.4631 | 0.2379 | 0.2389 | 0.00098 | [-0.0132, 0.0149] | 0.00193 | [-0.0263, 0.0290] |
| F2 | sog | PP1D_QB_OPP_PEN | M_PP1D_OPP | 76 | 0.3947 | 0.2356 | 0.2390 | 0.00343 | [-0.0067, 0.0136] | 0.00675 | [-0.0140, 0.0284] |
| F2 | sog | PP1D_QB_OPP_PEN | M_FULL | 76 | 0.3947 | 0.2341 | 0.2390 | 0.00498 | [-0.0153, 0.0261] | 0.01066 | [-0.0320, 0.0566] |
| F2 | sog | PP1D_QB_OPP_PKWEAK | M_PP1D_OPP | 68 | 0.4853 | 0.2372 | 0.2361 | -0.00107 | [-0.0111, 0.0083] | -0.00208 | [-0.0227, 0.0172] |
| F2 | sog | PP1D_QB_OPP_PKWEAK | M_FULL | 68 | 0.4853 | 0.2333 | 0.2361 | 0.00285 | [-0.0169, 0.0214] | 0.00557 | [-0.0327, 0.0448] |
| F2 | sog | PP1D_QB_OPP_BOTH | M_PP1D_OPP | 30 | 0.3667 | 0.2436 | 0.2405 | -0.00310 | [-0.0206, 0.0150] | -0.00655 | [-0.0451, 0.0277] |
| F2 | sog | PP1D_QB_OPP_BOTH | M_FULL | 30 | 0.3667 | 0.2467 | 0.2405 | -0.00615 | [-0.0395, 0.0265] | -0.01416 | [-0.0869, 0.0560] |
- F2 sog cell coverage: `{"PP1D_QB": {"band_n": 149, "gids": 88, "hit": 0.463087}, "PP1D_QB_OPP_PEN": {"band_n": 76, "gids": 61, "hit": 0.394737}, "PP1D_QB_OPP_PKWEAK": {"band_n": 68, "gids": 58, "hit": 0.485294}, "PP1D_QB_OPP_BOTH": {"band_n": 30, "gids": 28, "hit": 0.366667}}`

### 4c. Creative univariate t2735u candidates (35-70 band, F1/F2 OOS)
| Candidate | mean dBrier (35-70 OOS) | n_fold_stats | sample |
|---|---:|---:|---|
| pp1d_x_close | -0.00483 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.008771, "dLogLoss": -0.018665, "ci_gid_dBrier": [-0.015135, -0.002799], "ci_date_dBrier": [-0.015615, -0.002621], "p_gid_dBrier": 0.996502, "p_date_dBrier": 0.997501}, "sog": {"n": 1257, "dBrier": -0.005562, "dLogLoss` |
| pp1d_x_opp_ca | -0.00495 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.008903, "dLogLoss": -0.018939, "ci_gid_dBrier": [-0.015594, -0.002718], "ci_date_dBrier": [-0.015263, -0.002493], "p_gid_dBrier": 0.998001, "p_date_dBrier": 0.997501}, "sog": {"n": 1257, "dBrier": -0.005557, "dLogLoss` |
| d_point_x_pp1d_opp_pk | -0.00496 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.008933, "dLogLoss": -0.018925, "ci_gid_dBrier": [-0.015135, -0.003325], "ci_date_dBrier": [-0.0152, -0.002858], "p_gid_dBrier": 0.9995, "p_date_dBrier": 0.997501}, "sog": {"n": 1257, "dBrier": -0.005914, "dLogLoss": -` |
| pp1d_x_opp_sog_a | -0.00497 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.00901, "dLogLoss": -0.019166, "ci_gid_dBrier": [-0.015476, -0.002863], "ci_date_dBrier": [-0.01565, -0.002782], "p_gid_dBrier": 0.999, "p_date_dBrier": 0.998001}, "sog": {"n": 1257, "dBrier": -0.005588, "dLogLoss": -0` |
| pp1d_x_trail_script | -0.00498 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.008914, "dLogLoss": -0.018997, "ci_gid_dBrier": [-0.015089, -0.00278], "ci_date_dBrier": [-0.015657, -0.002558], "p_gid_dBrier": 0.998501, "p_date_dBrier": 0.9995}, "sog": {"n": 1257, "dBrier": -0.005709, "dLogLoss": ` |
| pp1d_toi_x_opp_pen | -0.00499 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.008894, "dLogLoss": -0.01892, "ci_gid_dBrier": [-0.015394, -0.002857], "ci_date_dBrier": [-0.01531, -0.002936], "p_gid_dBrier": 0.998501, "p_date_dBrier": 0.998501}, "sog": {"n": 1257, "dBrier": -0.005716, "dLogLoss":` |
| pp1d_qb_x_opp_pen | -0.00500 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.008885, "dLogLoss": -0.018917, "ci_gid_dBrier": [-0.015404, -0.00274], "ci_date_dBrier": [-0.015488, -0.002646], "p_gid_dBrier": 0.997001, "p_date_dBrier": 0.999}, "sog": {"n": 1257, "dBrier": -0.005636, "dLogLoss": -` |
| pp1d_x_opp_pen | -0.00501 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.008944, "dLogLoss": -0.019034, "ci_gid_dBrier": [-0.015729, -0.003056], "ci_date_dBrier": [-0.0157, -0.003352], "p_gid_dBrier": 0.9995, "p_date_dBrier": 0.9995}, "sog": {"n": 1257, "dBrier": -0.005743, "dLogLoss": -0.` |
| pp1d_pace_weak | -0.00503 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.008982, "dLogLoss": -0.019131, "ci_gid_dBrier": [-0.015395, -0.003199], "ci_date_dBrier": [-0.015287, -0.003215], "p_gid_dBrier": 0.9995, "p_date_dBrier": 0.998001}, "sog": {"n": 1257, "dBrier": -0.006031, "dLogLoss":` |
| pp1d_qb_x_opp_pen_pk | -0.00504 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.009026, "dLogLoss": -0.019181, "ci_gid_dBrier": [-0.015608, -0.003093], "ci_date_dBrier": [-0.015543, -0.002953], "p_gid_dBrier": 0.999, "p_date_dBrier": 0.996502}, "sog": {"n": 1257, "dBrier": -0.005634, "dLogLoss": ` |
| pp1d_x_team_pp_conv | -0.00504 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.008944, "dLogLoss": -0.019052, "ci_gid_dBrier": [-0.015451, -0.002958], "ci_date_dBrier": [-0.015223, -0.002876], "p_gid_dBrier": 0.998501, "p_date_dBrier": 0.999}, "sog": {"n": 1257, "dBrier": -0.005917, "dLogLoss": ` |
| d_assist_x_pp1d_opp_pen | -0.00505 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.008593, "dLogLoss": -0.018288, "ci_gid_dBrier": [-0.014575, -0.002561], "ci_date_dBrier": [-0.015066, -0.002743], "p_gid_dBrier": 0.9995, "p_date_dBrier": 0.996502}, "sog": {"n": 1257, "dBrier": -0.006286, "dLogLoss":` |
| pp1d_toi_x_opp_pk | -0.00509 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.00934, "dLogLoss": -0.019791, "ci_gid_dBrier": [-0.015683, -0.003075], "ci_date_dBrier": [-0.015632, -0.00342], "p_gid_dBrier": 0.998001, "p_date_dBrier": 0.999}, "sog": {"n": 1257, "dBrier": -0.005704, "dLogLoss": -0` |
| d_sog_x_pp1d_opp_pen_pk | -0.00510 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.009316, "dLogLoss": -0.019741, "ci_gid_dBrier": [-0.015752, -0.003478], "ci_date_dBrier": [-0.015602, -0.003325], "p_gid_dBrier": 0.999, "p_date_dBrier": 0.9995}, "sog": {"n": 1257, "dBrier": -0.005711, "dLogLoss": -0` |
| pp1d_x_opp_pk_xga | -0.00514 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.009539, "dLogLoss": -0.020218, "ci_gid_dBrier": [-0.016026, -0.00331], "ci_date_dBrier": [-0.016217, -0.003572], "p_gid_dBrier": 0.9995, "p_date_dBrier": 0.9995}, "sog": {"n": 1257, "dBrier": -0.005665, "dLogLoss": -0` |
| pp1d_x_opp_pen_pk | -0.00516 | 4 | `{"F1": {"points": {"n": 1239, "dBrier": -0.009584, "dLogLoss": -0.020301, "ci_gid_dBrier": [-0.015988, -0.004034], "ci_date_dBrier": [-0.016259, -0.003339], "p_gid_dBrier": 1.0, "p_date_dBrier": 0.998001}, "sog": {"n": 1257, "dBrier": -0.00572, "dLogLoss": -0.` |

## 5. F3 Dec-2026 real Kalshi KXNHLPTS YES (vs Kalshi mid + real-ask taker ROI)
| Model | Band | Arm | n | n_dates | hit | mean_ask | mean_model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier vs mid | dLL vs mid |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| EXACT_PMF | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1840 | -0.1346 | [-0.2465, -0.0171] | [-0.2307, -0.0364] | -0.00835 | -0.02899 |
| EXACT_PMF | ALL | POS_EDGE | 603 | 14 | 0.1609 | 0.1952 | 0.2741 | -0.2352 | [-0.4163, -0.0411] | [-0.3780, -0.0843] | -0.01583 | -0.04302 |
| EXACT_PMF | ALL | TOP_EDGE_20 | 412 | 14 | 0.1723 | 0.2038 | 0.3061 | -0.2141 | [-0.4193, -0.0043] | [-0.3564, -0.0415] | -0.02100 | -0.05698 |
| EXACT_PMF | ALL | TOP_EDGE_10 | 206 | 14 | 0.1553 | 0.1914 | 0.3320 | -0.2481 | [-0.4766, -0.0032] | [-0.3793, -0.0269] | -0.03394 | -0.08942 |
| EXACT_PMF | ALL | RULE_PP1D_QB | 195 | 14 | 0.1641 | 0.1699 | 0.1806 | -0.1086 | [-0.3969, 0.1860] | [-0.3155, 0.1390] | -0.00799 | -0.03320 |
| EXACT_PMF | ALL | RULE_PP1D_OPP_PEN | 141 | 14 | 0.1631 | 0.1720 | 0.1783 | -0.1241 | [-0.4365, 0.2150] | [-0.4366, 0.1553] | -0.00855 | -0.03579 |
| EXACT_PMF | ALL | RULE_PP1D_OPP_PKWEAK | 43 | 13 | 0.1860 | 0.1802 | 0.2016 | -0.0499 | [-0.5782, 0.5487] | [-0.5080, 0.4201] | -0.01000 | -0.03242 |
| EXACT_PMF | ALL | RULE_PP1D_OPP_BOTH | 23 | 12 | 0.3043 | 0.1926 | 0.1922 | 0.4583 | [-0.3521, 1.3202] | [-0.2925, 1.1318] | 0.00420 | 0.01004 |
| EXACT_PMF | ALL | RULE_PP1D_HI_PP | 321 | 14 | 0.1776 | 0.1880 | 0.1742 | -0.1240 | [-0.3217, 0.0890] | [-0.2279, -0.0250] | -0.00803 | -0.02909 |
| EXACT_PMF | 35_70 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3311 | 0.0361 | [-0.1583, 0.2322] | [-0.2173, 0.2836] | -0.01811 | -0.04260 |
| EXACT_PMF | 35_70 | POS_EDGE | 37 | 13 | 0.3514 | 0.3811 | 0.4682 | -0.1240 | [-0.4692, 0.2575] | [-0.5181, 0.1956] | -0.00979 | -0.01889 |
| EXACT_PMF | 35_70 | TOP_EDGE_20 | 28 | 10 | 0.3929 | 0.3821 | 0.4865 | -0.0231 | [-0.4146, 0.3835] | [-0.4451, 0.4232] | -0.00836 | -0.01523 |
| EXACT_PMF | 35_70 | TOP_EDGE_10 | 14 | 7 | 0.4286 | 0.3879 | 0.5330 | 0.0508 | [-0.5193, 0.6052] | [-0.4662, 0.7293] | -0.01146 | -0.01961 |
| EXACT_PMF | 35_70 | RULE_PP1D_QB | 3 | 3 | 0.3333 | 0.3867 | 0.3878 | -0.1803 | [-1.0000, 1.7027] | [-1.0000, 1.7027] | -0.07939 | -0.17105 |
| EXACT_PMF | 35_70 | RULE_PP1D_OPP_PEN | 3 | 3 | 0.3333 | 0.3867 | 0.3878 | -0.1803 | [-1.0000, 1.7027] | [-1.0000, 1.7027] | -0.07939 | -0.17105 |
| EXACT_PMF | 35_70 | RULE_PP1D_OPP_PKWEAK | 1 | 1 | 1.0000 | 0.3500 | 0.2616 | 1.7027 | - | - | -0.10966 | -0.26220 |
| EXACT_PMF | 35_70 | RULE_PP1D_OPP_BOTH | 1 | 1 | 1.0000 | 0.3500 | 0.2616 | 1.7027 | - | - | -0.10966 | -0.26220 |
| EXACT_PMF | 35_70 | RULE_PP1D_HI_PP | 19 | 9 | 0.3158 | 0.3784 | 0.3261 | -0.2074 | [-0.7207, 0.2755] | [-0.7024, 0.3246] | -0.03435 | -0.07763 |
| M_CORE | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1503 | -0.1346 | [-0.2532, -0.0195] | [-0.2232, -0.0265] | -0.00247 | -0.01100 |
| M_CORE | ALL | POS_EDGE | 49 | 13 | 0.4286 | 0.3484 | 0.3828 | 0.1634 | [-0.2299, 0.5409] | [-0.1642, 0.5034] | 0.00425 | 0.00950 |
| M_CORE | 35_70 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3438 | 0.0361 | [-0.1664, 0.2398] | [-0.2178, 0.2920] | -0.00627 | -0.01576 |
| M_CORE | 35_70 | POS_EDGE | 20 | 11 | 0.4500 | 0.3795 | 0.4157 | 0.1264 | [-0.4506, 0.7113] | [-0.7085, 0.7032] | 0.00056 | 0.00151 |
| M_PP1D_OPP | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1433 | -0.1346 | [-0.2484, -0.0156] | [-0.2287, -0.0321] | -0.00278 | -0.01274 |
| M_PP1D_OPP | ALL | POS_EDGE | 48 | 11 | 0.2708 | 0.3140 | 0.3484 | -0.1875 | [-0.5373, 0.2150] | [-0.4633, 0.1994] | -0.00583 | -0.01311 |
| M_PP1D_OPP | ALL | TOP_EDGE_20 | 412 | 14 | 0.1748 | 0.1977 | 0.1853 | -0.1764 | [-0.3362, 0.0025] | [-0.3951, 0.0927] | -0.00002 | 0.00007 |
| M_PP1D_OPP | ALL | TOP_EDGE_10 | 206 | 14 | 0.2330 | 0.2449 | 0.2474 | -0.1086 | [-0.3206, 0.1201] | [-0.3820, 0.1933] | -0.00076 | -0.00186 |
| M_PP1D_OPP | ALL | RULE_PP1D_QB | 195 | 14 | 0.1641 | 0.1699 | 0.1098 | -0.1086 | [-0.3963, 0.1785] | [-0.3201, 0.1167] | -0.00577 | -0.02626 |
| M_PP1D_OPP | ALL | RULE_PP1D_OPP_PEN | 141 | 14 | 0.1631 | 0.1720 | 0.1166 | -0.1241 | [-0.4416, 0.2113] | [-0.4390, 0.1412] | -0.00466 | -0.02152 |
| M_PP1D_OPP | ALL | RULE_PP1D_OPP_PKWEAK | 43 | 13 | 0.1860 | 0.1802 | 0.1251 | -0.0499 | [-0.5531, 0.5667] | [-0.4914, 0.4456] | -0.00094 | -0.00708 |
| M_PP1D_OPP | ALL | RULE_PP1D_OPP_BOTH | 23 | 12 | 0.3043 | 0.1926 | 0.1381 | 0.4583 | [-0.3737, 1.3454] | [-0.3275, 1.1234] | -0.01001 | -0.04712 |
| M_PP1D_OPP | ALL | RULE_PP1D_HI_PP | 321 | 14 | 0.1776 | 0.1880 | 0.1403 | -0.1240 | [-0.3222, 0.0950] | [-0.2260, -0.0236] | -0.00438 | -0.01664 |
| M_PP1D_OPP | 35_70 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3272 | 0.0361 | [-0.1658, 0.2258] | [-0.2213, 0.2798] | -0.01065 | -0.02512 |
| M_PP1D_OPP | 35_70 | POS_EDGE | 13 | 7 | 0.2308 | 0.3823 | 0.4262 | -0.4264 | [-0.8267, 0.1495] | [-0.8489, 0.1601] | -0.01949 | -0.03986 |
| M_PP1D_OPP | 35_70 | TOP_EDGE_20 | 28 | 10 | 0.4643 | 0.3804 | 0.4010 | 0.1597 | [-0.2864, 0.6253] | [-0.4967, 0.8321] | -0.00633 | -0.01261 |
| M_PP1D_OPP | 35_70 | TOP_EDGE_10 | 14 | 7 | 0.2857 | 0.3800 | 0.4220 | -0.2857 | [-0.8148, 0.3566] | [-0.8660, 0.4682] | -0.01605 | -0.03254 |
| M_PP1D_OPP | 35_70 | RULE_PP1D_QB | 3 | 3 | 0.3333 | 0.3867 | 0.2876 | -0.1803 | [-1.0000, 1.7027] | [-1.0000, 1.7027] | 0.04220 | 0.09907 |
| M_PP1D_OPP | 35_70 | RULE_PP1D_OPP_PEN | 3 | 3 | 0.3333 | 0.3867 | 0.2876 | -0.1803 | [-1.0000, 1.7027] | [-1.0000, 1.7027] | 0.04220 | 0.09907 |
| M_PP1D_OPP | 35_70 | RULE_PP1D_OPP_PKWEAK | 1 | 1 | 1.0000 | 0.3500 | 0.3170 | 1.7027 | - | - | -0.03086 | -0.06997 |
| M_PP1D_OPP | 35_70 | RULE_PP1D_OPP_BOTH | 1 | 1 | 1.0000 | 0.3500 | 0.3170 | 1.7027 | - | - | -0.03086 | -0.06997 |
| M_PP1D_OPP | 35_70 | RULE_PP1D_HI_PP | 19 | 9 | 0.3158 | 0.3784 | 0.3443 | -0.2074 | [-0.7187, 0.3282] | [-0.7024, 0.2950] | 0.00481 | 0.01254 |
| M_DEC | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1413 | -0.1346 | [-0.2467, -0.0183] | [-0.2278, -0.0358] | -0.00336 | -0.01504 |
| M_DEC | ALL | POS_EDGE | 38 | 12 | 0.2895 | 0.3032 | 0.3356 | -0.1013 | [-0.4765, 0.3135] | [-0.4898, 0.4510] | -0.00341 | -0.01068 |
| M_DEC | 35_70 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3171 | 0.0361 | [-0.1620, 0.2429] | [-0.2201, 0.2776] | -0.01155 | -0.02804 |
| M_DEC | 35_70 | POS_EDGE | 9 | 7 | 0.4444 | 0.3811 | 0.4210 | 0.1080 | [-0.7183, 0.9127] | [-0.4737, 0.7456] | -0.00215 | -0.00407 |
| M_CREATIVE | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1505 | -0.1346 | [-0.2410, -0.0127] | [-0.2279, -0.0356] | -0.00252 | -0.01170 |
| M_CREATIVE | ALL | POS_EDGE | 62 | 13 | 0.3387 | 0.3063 | 0.3451 | 0.0417 | [-0.2674, 0.3699] | [-0.3538, 0.4746] | 0.00050 | -0.00190 |
| M_CREATIVE | 35_70 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3433 | 0.0361 | [-0.1576, 0.2303] | [-0.2319, 0.2859] | -0.00602 | -0.01493 |
| M_CREATIVE | 35_70 | POS_EDGE | 18 | 9 | 0.5000 | 0.3861 | 0.4245 | 0.2312 | [-0.4127, 0.8362] | [-0.7084, 0.8413] | 0.00246 | 0.00572 |
| M_FULL | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1281 | -0.1346 | [-0.2477, -0.0234] | [-0.2317, -0.0324] | -0.00412 | -0.01858 |
| M_FULL | ALL | POS_EDGE | 43 | 11 | 0.3721 | 0.3019 | 0.3480 | 0.1569 | [-0.2701, 0.5873] | [-0.2007, 0.4959] | 0.00377 | 0.00732 |
| M_FULL | ALL | TOP_EDGE_20 | 412 | 14 | 0.1626 | 0.1747 | 0.1588 | -0.1365 | [-0.3428, 0.0842] | [-0.3872, 0.1168] | 0.00110 | 0.00471 |
| M_FULL | ALL | TOP_EDGE_10 | 206 | 14 | 0.2282 | 0.2076 | 0.2092 | 0.0240 | [-0.2376, 0.3019] | [-0.2564, 0.3015] | 0.00055 | 0.00120 |
| M_FULL | ALL | RULE_PP1D_QB | 195 | 14 | 0.1641 | 0.1699 | 0.0944 | -0.1086 | [-0.3840, 0.1828] | [-0.3046, 0.1236] | -0.00723 | -0.03613 |
| M_FULL | ALL | RULE_PP1D_OPP_PEN | 141 | 14 | 0.1631 | 0.1720 | 0.1015 | -0.1241 | [-0.4488, 0.1974] | [-0.4229, 0.1490] | -0.00585 | -0.02732 |
| M_FULL | ALL | RULE_PP1D_OPP_PKWEAK | 43 | 13 | 0.1860 | 0.1802 | 0.1113 | -0.0499 | [-0.5736, 0.5477] | [-0.5033, 0.4061] | 0.00173 | 0.01238 |
| M_FULL | ALL | RULE_PP1D_OPP_BOTH | 23 | 12 | 0.3043 | 0.1926 | 0.1326 | 0.4583 | [-0.3686, 1.3707] | [-0.2958, 1.1378] | -0.00855 | -0.02676 |
| M_FULL | ALL | RULE_PP1D_HI_PP | 321 | 14 | 0.1776 | 0.1880 | 0.1248 | -0.1240 | [-0.3198, 0.0870] | [-0.2322, -0.0202] | -0.00521 | -0.02322 |
| M_FULL | 35_70 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.2920 | 0.0361 | [-0.1607, 0.2210] | [-0.2218, 0.2728] | -0.01444 | -0.03617 |
| M_FULL | 35_70 | POS_EDGE | 10 | 6 | 0.4000 | 0.3660 | 0.4252 | 0.0363 | [-0.7183, 0.7804] | [-0.6815, 0.8421] | 0.00174 | 0.00493 |
| M_FULL | 35_70 | TOP_EDGE_20 | 28 | 9 | 0.4286 | 0.3796 | 0.3974 | 0.0724 | [-0.4536, 0.6454] | [-0.5643, 0.8171] | 0.00026 | 0.00091 |
| M_FULL | 35_70 | TOP_EDGE_10 | 14 | 7 | 0.4286 | 0.3743 | 0.4198 | 0.0870 | [-0.4718, 0.7483] | [-0.6241, 0.8293] | 0.00168 | 0.00459 |
| M_FULL | 35_70 | RULE_PP1D_QB | 3 | 3 | 0.3333 | 0.3867 | 0.2587 | -0.1803 | [-1.0000, 1.7027] | [-1.0000, 1.7027] | 0.01320 | 0.03146 |
| M_FULL | 35_70 | RULE_PP1D_OPP_PEN | 3 | 3 | 0.3333 | 0.3867 | 0.2587 | -0.1803 | [-1.0000, 1.7027] | [-1.0000, 1.7027] | 0.01320 | 0.03146 |
| M_FULL | 35_70 | RULE_PP1D_OPP_PKWEAK | 1 | 1 | 1.0000 | 0.3500 | 0.2526 | 1.7027 | - | - | -0.12305 | -0.29724 |
| M_FULL | 35_70 | RULE_PP1D_OPP_BOTH | 1 | 1 | 1.0000 | 0.3500 | 0.2526 | 1.7027 | - | - | -0.12305 | -0.29724 |
| M_FULL | 35_70 | RULE_PP1D_HI_PP | 19 | 9 | 0.3158 | 0.3784 | 0.3257 | -0.2074 | [-0.7218, 0.2954] | [-0.7085, 0.2740] | -0.00018 | -0.00016 |
- F3 band counts: `{"ALL": {"n_all_yes": 2060, "n_dates": 14}, "35_70": {"n_all_yes": 139, "n_dates": 14}}`; rule quantiles: `{"q_pp_d60": 0.153445, "q_pp_d50": 0.109046, "q_opp_pen50": 3.45658, "q_opp_pk50": 0.194927}`.

## 6. Multiplicity, gates, and verdict
- Formal tests=428; BH q<=0.05 gid=0, date=0; Holm gid=0; by-family: `{"FBQ691_F3_MAKER_AS": {"n": 6, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ691_F3_MAKER_ROI": {"n": 9, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ691_F3_MID": {"n": 24, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ691_F3_TAKER_ROI": {"n": 53, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ691_HIST_CELL": {"n": 64, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ691_HIST_CREATIVE": {"n": 128, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ691_HIST_DBRIER": {"n": 72, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ691_HIST_DLL": {"n": 72, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}}`.
- Historical B1 dual-metric arms/bands passing=0: `[]`; targeted cell passes=0; F3 Kalshi-mid passes=0: `[]`; F3 ROI 15+date passes=0; maker AS reduction hits=0.
- Historical both-baseline verification unavailable (no 2023-26 Kalshi mid); hist both-baseline pass=False. F3 KXNHLPTS 14 settled ET dates (<15) and KXNHLSOG zero quotes/results; f3 coverage gate=True.
- Gate note: `Strict prompt gate: EDGE requires beating BOTH real-vig B1_market_close AND Kalshi mid on F1/F2 OOS dual-metric Brier/log-loss (clustered CI>0, BH q<=0.05) AND positive net-fee F3 real-ask/maker fill-conditional ROI on 15+ ET Dec-2026 slate_dates. No historical Kalshi mid exists for 2023-26 NHL props (quote_time_log starts 2026-12-03), so both-baseline F1/F2 is unverifiable and never certified; F1/F2 scores below use real-vig consensus_main B1_market_close only. F3 KXNHLPTS covers 14 settled ET dates (<15) and KXNHLSOG has zero quotes/results; strict verdict is therefore NO EDGE unless both-baseline and 15-date gates structurally pass (they cannot here); actual B1/mid/ROI diagnostics are reported.`
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 7. Maker adverse-selection simulation (strict min ask<=L at bid, fill-conditional)
- Source `fbq404_work/shadow_sim.parquet`; rows=282, tickers=282, gids=33, ET dates=6 (<15 => diagnostic only, no maker-ROI claim); `raw_shadow_quotes_db_used=False`.
| Band | Posting | Mask | n | n_fill | fill_rate | y_all | y_fill | adverse_vs_all | maker ROI fill | CI(gid) | CI(date) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| ALL | bid | ALL_YES | 282 | 59 | 0.2092 | 0.2305 | 0.1017 | -0.1288 | -0.5448 | [-0.8249, -0.1079] | [-0.7822, -0.2790] |
| ALL | bid | RULE_PP1D_QB | 16 | 8 | 0.5000 | 0.1250 | 0.0000 | -0.1250 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| ALL | bid | RULE_PP1D_OPP_PEN | 15 | 8 | 0.5333 | 0.1333 | 0.0000 | -0.1333 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| ALL | bid | RULE_PP1D_HI_PP | 33 | 9 | 0.2727 | 0.2121 | 0.0000 | -0.2121 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| ALL | bid1c | ALL_YES | 282 | 105 | 0.3723 | 0.2305 | 0.1714 | -0.0591 | -0.2376 | [-0.5806, 0.1263] | [-0.6522, -0.1165] |
| 35_70 | bid | ALL_YES | 34 | 4 | 0.1176 | 0.4412 | 0.0000 | -0.4412 | - | - | - |
| 35_70 | bid | RULE_PP1D_HI_PP | 3 | 0 | 0.0000 | 0.3333 | - | - | - | - | - |
| 35_70 | bid1c | ALL_YES | 34 | 11 | 0.3235 | 0.4412 | 0.2727 | -0.1684 | -0.3007 | [-1.0000, 0.5544] | [-0.6721, 0.3333] |

## 8. Frozen evaluator / blind recompute
- Primary F3 rows=139, variant=FBQ691_PRIMARY_F3_OOS_35_70, n_dates=14, frozen metrics: `{"n": 139, "n_priced": 139, "hit_rate": 0.417266, "roi_pre_fee": 0.099717, "roi_post_fee": 0.048355, "p_value_roi_post_fee_le0": 0.325337, "brier_model": 0.261094, "brier_market": 0.24597, "brier_skill_vs_market": -0.061486, "log_loss": 0.723089}`; blind_recompute result=REPRO_OK_NO_EDGE. Temporary prediction dumps deleted.

## 9. Guardrails & limitations
- Read-only derived parquet/JSONL only; DBs opened strictly read-only `?mode=ro` for audit only; zero writes/INSERT/UPDATE/VACUUM; zero `translated_main_fair`/synthetic-ask rows; real-vig `consensus_main`/book fair + real Kalshi YES/NO asks; ET slate_date joins; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; B=2000 gid/date clustered bootstrap; BH+Holm multiplicity; zero live wiring/bets/APIs/secrets/git commit/push.
- Structural limits: no historical F1/F2 Kalshi mid (quote_time_log starts 2026-12-03) => strict both-baseline F1/F2 unverifiable; KXNHLSOG absent from F3 store => F3 H1 SOG leg untestable; KXNHLPTS F3 has 14 settled ET dates (<15) => strict 15-date ROI gate fails; raw NHL PBP/shifts archived => 5v5/PP1 components latent.
- Artifacts: script `fbq691_nhl_f3_defenseman_pp1_quarterback_assist_sog_hidden_locks.py`, JSON `fbq691_nhl_f3_defenseman_pp1_quarterback_assist_sog_hidden_locks.json`, report `fbq691_nhl_f3_defenseman_pp1_quarterback_assist_sog_hidden_locks.md`, 5-line verified summary appended to `MASTER_FINDINGS.md`.
