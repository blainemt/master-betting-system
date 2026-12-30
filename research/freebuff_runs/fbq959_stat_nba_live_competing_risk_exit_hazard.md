# FBQ-959: Competing-Risk Survival Model for NBA Player Exits

- Study: `FBQ-959` | generated: 2026-12-29T21:31:17Z | seed: 9592026 | B=2000
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 102 | BH q<=0.05: 77 (beneficial 77) | Holm<=0.05: 0 (beneficial 0)

## Bottom Line (strongest counterargument first)
- **Counterargument:** The NBA market and standard pregame projections already encode each player's minutes, foul rate, role and blowout tendency. In-game score, clock and fouls are visible to live traders, so any remaining production adjustment is likely priced live; fees and spread can exceed the residual. Also, no archived live in-game quotes were available locally, so ROI cannot be certified against executable live prices.
- **Verdict basis:** No live in-game market quotes are present locally (quote_time_log/panel are pregame only: `pregame=True`); historical lines are pregame real-vig consensus and F3 panel is T-16..27 min pregame real Kalshi asks. EDGE is therefore structurally unavailable and the verdict is capped below EDGE. Predictive tests are reported across F1/F2/F3.
- **Deployable-fix gate:** FAIL on the pre-registered primary check (competing-risk model MSE vs naive state-adjusted hybrid at Q4 start, pts and rebounds, F1+F2 significant and F3 same direction).

## Data & Fixed Split
- PBP extraction: games_ok=3,847, OT excluded=188, skipped=2, bad_subs=48; validation vs box: pts MAE=0.0105 exact=0.9955, reb MAE=0.0075 exact=0.9926, pf MAE=0.1129 exact=0.8968; sources={'season_2023': {'games_ok': 1172, 'source': 'parquet'}, 'season_2024': {'games_ok': 1170, 'source': 'parquet'}, 'season_2025': {'files': 1237, 'games_ok': 1176, 'source': 'slim'}, 'season_2026': {'files': 346, 'games_ok': 329, 'source': 'raw'}}.
- Landmark rows=111,733 games=3,765 dates=527 seasons={'2023': 1118, '2024': 1160, '2025': 1158, '2026': 329}; landmarks per type={'1': 37193, '2': 37364, '3': 37176}; priors strictly prior date (n_prior>=3).
- Historical real-vig consensus lines (PTS+REB) rows=38,079; fair==ask banned rows used=0. F3 Kalshi main lines rows=2,437 (games matched to PBP=1,956); F3 dates=['2026-10-20', '2026-10-21', '2026-10-22', '2026-10-23', '2026-10-24', '2026-10-25', '2026-10-26', '2026-10-27', '2026-10-28', '2026-10-29', '2026-10-30', '2026-10-31', '2026-11-01', '2026-11-02', '2026-11-04', '2026-11-05', '2026-11-06', '2026-11-07', '2026-11-08', '2026-11-09', '2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14', '2026-11-15', '2026-11-16', '2026-11-17', '2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-20', '2026-12-21', '2026-12-25'].
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 canonical FBQ-911 Design B rolling-origin folds on 2026-27 Dec ET dates (train 12-03..06 -> test 12-07..13; train 12-03..13 -> test 12-14..19; train 12-03..19 -> test 12-21..27). Nov 28-29 excluded; ET dates from America/New_York; zero game overlap.
- Guardrails: no SQLite opened; synthetic-ask `translated_main_fair` rows used=0; historical real-vig consensus; F3 real Kalshi asks; exact taker fee ceil(0.07*p*(1-p)*100)/100; spread<=0.05 for F3; DNP excluded via box min>0; no maker-ROI claim; no independent SGP baseline; no bets/APIs.

## Model
- Discrete-time competing-risk hazard in 2-minute buckets from each landmark (Q2/Q3/Q4 start) to regulation end: exit causes = foul exit (foul-out + foul-trouble sub), blowout removal (Q4, |margin|>=15), routine substitution; plus re-entry hazard. Multinomial logistic exit hazard + binary logistic entry hazard, fitted on earlier-season (or earlier-date) transitions only, then forward-simulated to expected remaining on-court minutes (re-entry allowed).
- Remaining points/rebounds = Poisson rate model on simulated expected remaining minutes (`logM`) plus causal prior rate, observed rate so far, fouls, margin, pace and landmark. Baselines: B1_market_close (pregame real-vig / Kalshi mid), B_prior (pregame prior mean/sd), B_hybrid (points so far + prior per-game rate x remaining time fraction, same residual sigma).
- Feature-discovery candidates from local PBP (WF-tested, included in BH/Holm): `foul_pressure`, `stint_min` (continuous on-court fatigue), `pace_per_min` (game pace so far), `margin_x_q4`, `fouls_x_q4`, `hot_ratio` (shrunk observed vs prior scoring rate).

## Predictive Results (remaining production, test landmarks Q3/Q4)
| Fold | Stat | Landmark | n | RMSE_CR | RMSE_naive | RMSE_pregame | dRMSE(CR-naive) | MSE d CI_gid | MSE d CI_date | p_no_impr |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | PTS | Q3 | 11544 | 4.7162 | 4.8704 | 4.8704 | -0.1542 | [-1.7526, -1.2025] | [-1.7864, -1.1933] | 0.0005 |
| F1 | PTS | Q4 | 11503 | 3.1849 | 3.2645 | 3.2645 | -0.0796 | [-0.6104, -0.4199] | [-0.6182, -0.4145] | 0.0005 |
| F1 | REB | Q3 | 11544 | 1.8153 | 1.8652 | 1.8652 | -0.0499 | [-0.2337, -0.1351] | [-0.2442, -0.1309] | 0.0005 |
| F1 | REB | Q4 | 11503 | 1.2291 | 1.2595 | 1.2595 | -0.0304 | [-0.0949, -0.0559] | [-0.1010, -0.0526] | 0.0005 |
| F2 | PTS | Q3 | 11523 | 4.6870 | 4.8808 | 4.8808 | -0.1938 | [-2.1567, -1.5894] | [-2.1999, -1.5352] | 0.0005 |
| F2 | PTS | Q4 | 11478 | 3.1583 | 3.2678 | 3.2678 | -0.1095 | [-0.8058, -0.6009] | [-0.8210, -0.5804] | 0.0005 |
| F2 | REB | Q3 | 11523 | 1.7568 | 1.8065 | 1.8065 | -0.0497 | [-0.2259, -0.1278] | [-0.2427, -0.1164] | 0.0005 |
| F2 | REB | Q4 | 11478 | 1.2236 | 1.2523 | 1.2523 | -0.0287 | [-0.0894, -0.0534] | [-0.0914, -0.0514] | 0.0005 |
| F3a | PTS | Q3 | 319 | 4.3431 | 4.5027 | 4.5027 | -0.1595 | [-3.3311, +0.5063] | [-2.0381, +0.2743] | 0.0675 |
| F3a | PTS | Q4 | 320 | 3.2139 | 3.1588 | 3.1588 | 0.0551 | [-0.3450, +1.0834] | [-0.3986, +1.3310] | 0.8356 |
| F3a | REB | Q3 | 319 | 1.9030 | 1.8593 | 1.8593 | 0.0437 | [-0.0829, +0.4192] | [-0.0767, +0.5271] | 0.9005 |
| F3a | REB | Q4 | 320 | 1.1872 | 1.1698 | 1.1698 | 0.0173 | [-0.0296, +0.1171] | [+0.0222, +0.0764] | 0.9995 |
| F3b | PTS | Q3 | 440 | 4.7434 | 4.8152 | 4.8152 | -0.0717 | [-1.8873, +0.4538] | [-1.8018, +0.2855] | 0.1274 |
| F3b | PTS | Q4 | 439 | 3.2190 | 3.2966 | 3.2966 | -0.0775 | [-1.0170, +0.0043] | [-0.9645, -0.3237] | 0.0280 |
| F3b | REB | Q3 | 440 | 1.8004 | 1.8205 | 1.8205 | -0.0202 | [-0.3205, +0.1678] | [-0.2739, +0.1492] | 0.2824 |
| F3b | REB | Q4 | 439 | 1.0758 | 1.0949 | 1.0949 | -0.0191 | [-0.0915, +0.0089] | [-0.0837, +0.0088] | 0.0615 |
| F3c | PTS | Q3 | 119 | 4.2010 | 4.2955 | 4.2955 | -0.0946 | [-2.7111, +0.7859] | [-0.9838, +0.0893] | 0.2534 |
| F3c | PTS | Q4 | 117 | 3.0519 | 3.2232 | 3.2232 | -0.1713 | [-2.0652, -0.1403] | [-1.1137, -0.8874] | 0.0090 |
| F3c | REB | Q3 | 119 | 1.7878 | 1.8059 | 1.8059 | -0.0180 | [-0.1676, +0.0416] | [-0.1382, -0.0500] | 0.1249 |
| F3c | REB | Q4 | 117 | 1.1645 | 1.1911 | 1.1911 | -0.0266 | [-0.1559, +0.0161] | [-0.0942, -0.0562] | 0.0745 |

## Market Scoring (Brier / log-loss) and Diagnostic ROI
NOTE: market prices are pregame (real-vig consensus close historical; real Kalshi T-16..27m asks F3), NOT live in-game quotes. Beating pregame B1 mostly reflects in-game information being newer than a stale pregame line; it is NOT evidence of live-market edge. ROI rows are diagnostic only and NOT executable live.

| Fold | Stat | LM | n | games | dates | Brier_CR | Brier_mkt | dBrier(CR-mkt) | CI_gid | CI_date | dLL(CR-mkt) | pLL | dBrier(CR-hybrid) | pBrier_hyb |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | PTS | Q3 | 3675 | 414 | 161 | 0.1734 | 0.2492 | -0.0758 | [-0.0827, -0.0687] | [-0.0826, -0.0689] | -0.1714 | 0.0005 | -0.0014 | 0.1404 |
| F1 | PTS | Q4 | 3136 | 414 | 161 | 0.1321 | 0.2498 | -0.1177 | [-0.1241, -0.1118] | [-0.1238, -0.1119] | -0.2801 | 0.0005 | -0.0012 | 0.0330 |
| F1 | REB | Q3 | 3629 | 412 | 160 | 0.1667 | 0.2458 | -0.0791 | [-0.0852, -0.0726] | [-0.0855, -0.0723] | -0.1844 | 0.0005 | -0.0036 | 0.0010 |
| F1 | REB | Q4 | 3083 | 412 | 160 | 0.1223 | 0.2473 | -0.1250 | [-0.1305, -0.1191] | [-0.1303, -0.1194] | -0.2968 | 0.0005 | -0.0010 | 0.0785 |
| F2 | PTS | Q3 | 3497 | 406 | 154 | 0.1781 | 0.2494 | -0.0712 | [-0.0784, -0.0642] | [-0.0785, -0.0633] | -0.1594 | 0.0005 | -0.0051 | 0.0005 |
| F2 | PTS | Q4 | 2958 | 405 | 154 | 0.1338 | 0.2498 | -0.1161 | [-0.1227, -0.1101] | [-0.1226, -0.1097] | -0.2773 | 0.0005 | -0.0022 | 0.0025 |
| F2 | REB | Q3 | 3452 | 406 | 154 | 0.1677 | 0.2468 | -0.0791 | [-0.0863, -0.0722] | [-0.0857, -0.0723] | -0.1823 | 0.0005 | 0.0001 | 0.5542 |
| F2 | REB | Q4 | 2871 | 405 | 154 | 0.1206 | 0.2463 | -0.1256 | [-0.1312, -0.1199] | [-0.1315, -0.1199] | -0.3029 | 0.0005 | -0.0005 | 0.2404 |
| F3a | PTS | Q3 | 164 | 20 | 5 | 0.1528 | 0.2228 | -0.0701 | [-0.0998, -0.0396] | [-0.0823, -0.0472] | -0.1835 | 0.0005 | -0.0046 | 0.2849 |
| F3a | PTS | Q4 | 143 | 20 | 5 | 0.1038 | 0.2053 | -0.1016 | [-0.1280, -0.0752] | [-0.1277, -0.0573] | -0.2643 | 0.0005 | 0.0027 | 0.9085 |
| F3a | REB | Q3 | 226 | 32 | 6 | 0.1811 | 0.2465 | -0.0654 | [-0.0902, -0.0388] | [-0.0946, -0.0514] | -0.1454 | 0.0005 | 0.0072 | 0.9405 |
| F3a | REB | Q4 | 201 | 32 | 6 | 0.1166 | 0.2381 | -0.1215 | [-0.1446, -0.1007] | [-0.1372, -0.1033] | -0.3054 | 0.0005 | 0.0007 | 0.6202 |
| F3b | PTS | Q3 | 210 | 28 | 3 | 0.1784 | 0.2429 | -0.0644 | [-0.0923, -0.0313] | [-0.0807, -0.0439] | -0.1531 | 0.0005 | -0.0014 | 0.3913 |
| F3b | PTS | Q4 | 178 | 28 | 3 | 0.1355 | 0.2357 | -0.1002 | [-0.1260, -0.0710] | [-0.1448, -0.0707] | -0.2455 | 0.0005 | -0.0002 | 0.4533 |
| F3b | REB | Q3 | 195 | 28 | 3 | 0.1496 | 0.2332 | -0.0836 | [-0.1090, -0.0603] | [-0.1148, -0.0534] | -0.2059 | 0.0005 | -0.0020 | 0.4128 |
| F3b | REB | Q4 | 171 | 28 | 3 | 0.1067 | 0.2382 | -0.1315 | [-0.1508, -0.1135] | [-0.1388, -0.1257] | -0.3183 | 0.0005 | -0.0072 | 0.0010 |
| F3c | PTS | Q3 | 86 | 10 | 1 | 0.1610 | 0.2325 | -0.0715 | [-0.1193, -0.0295] | n/a | -0.1332 | 0.0645 | 0.0060 | 0.8761 |
| F3c | PTS | Q4 | 61 | 10 | 1 | 0.1588 | 0.2190 | -0.0603 | [-0.1076, -0.0189] | n/a | -0.1609 | 0.0005 | -0.0080 | 0.0365 |
| F3c | REB | Q3 | 86 | 10 | 1 | 0.1579 | 0.2367 | -0.0788 | [-0.1051, -0.0497] | n/a | -0.1941 | 0.0005 | -0.0044 | 0.1484 |
| F3c | REB | Q4 | 58 | 10 | 1 | 0.1283 | 0.2225 | -0.0942 | [-0.1254, -0.0683] | n/a | -0.2290 | 0.0005 | -0.0080 | 0.0420 |

| Fold | Stat | eligible | bets | dates | ROI_diag | CI_gid | CI_date | p_le0 | placebo_ROI |
|---|---|---|---|---|---|---|---|---|---|
| F1 | PTS | 3136 | 2795 | 161 | +52.59% | [+50.04%, +55.15%] | [+50.23%, +55.01%] | 0.0005 | -9.71% |
| F1 | REB | 3083 | 2814 | 160 | +54.98% | [+52.90%, +57.15%] | [+52.77%, +56.98%] | 0.0005 | -9.69% |
| F2 | PTS | 2958 | 2672 | 154 | +50.92% | [+48.34%, +53.35%] | [+47.79%, +53.63%] | 0.0005 | -9.63% |
| F2 | REB | 2871 | 2594 | 154 | +53.39% | [+50.96%, +55.67%] | [+50.87%, +55.70%] | 0.0005 | -9.49% |
| F3a | PTS | 140 | 134 | 5 | +47.02% | [+33.15%, +60.22%] | [+31.28%, +60.63%] | 0.0005 | +0.74% |
| F3a | REB | 191 | 179 | 6 | +57.67% | [+48.15%, +67.21%] | [+54.27%, +63.15%] | 0.0005 | -1.86% |
| F3b | PTS | 169 | 163 | 3 | +47.85% | [+33.13%, +60.04%] | [+38.81%, +68.74%] | 0.0005 | +3.11% |
| F3b | REB | 164 | 151 | 3 | +62.75% | [+53.93%, +71.84%] | [+61.37%, +64.36%] | 0.0005 | +1.47% |
| F3c | PTS | 59 | 54 | 1 | +34.85% | [+20.44%, +51.94%] | n/a | 0.0005 | +3.33% |
| F3c | REB | 52 | 50 | 1 | +60.03% | [+50.45%, +68.88%] | n/a | 0.0005 | +3.03% |

## Feature-Discovery Candidates (WF test, pts Q4 primary)
| Fold | Candidate | n | dMSE(cand-naive) | CI_gid | CI_date | p_raw | q_BH | q_Holm | RMSE | dRMSE_vs_base |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | foul_pressure | 11503 | -0.5180 | [-0.6188, -0.4143] | [-0.6256, -0.4177] | 0.0005 | 0.0007 | 1.0000 | 3.1842 | -0.0007 |
| F2 | foul_pressure | 11478 | -0.7173 | [-0.8235, -0.6179] | [-0.8459, -0.5977] | 0.0005 | 0.0007 | 1.0000 | 3.1561 | -0.0021 |
| F1 | stint_min | 11503 | -0.4383 | [-0.5364, -0.3418] | [-0.5503, -0.3319] | 0.0005 | 0.0007 | 0.0510 | 3.1967 | 0.0118 |
| F2 | stint_min | 11478 | -0.6568 | [-0.7551, -0.5566] | [-0.7774, -0.5383] | 0.0005 | 0.0007 | 0.0510 | 3.1657 | 0.0075 |
| F1 | pace_per_min | 11503 | -0.5128 | [-0.6121, -0.4141] | [-0.6196, -0.4109] | 0.0005 | 0.0007 | 1.0000 | 3.1850 | 0.0001 |
| F2 | pace_per_min | 11478 | -0.7043 | [-0.7985, -0.6000] | [-0.8236, -0.5912] | 0.0005 | 0.0007 | 0.0510 | 3.1582 | -0.0001 |
| F1 | margin_x_q4 | 11503 | -0.5036 | [-0.6122, -0.4012] | [-0.6228, -0.3919] | 0.0005 | 0.0007 | 1.0000 | 3.1865 | 0.0016 |
| F2 | margin_x_q4 | 11478 | -0.7172 | [-0.8254, -0.6109] | [-0.8475, -0.5951] | 0.0005 | 0.0007 | 0.0510 | 3.1562 | -0.0021 |
| F1 | fouls_x_q4 | 11503 | -0.5163 | [-0.6153, -0.4195] | [-0.6229, -0.4097] | 0.0005 | 0.0007 | 0.0510 | 3.1845 | -0.0004 |
| F2 | fouls_x_q4 | 11478 | -0.6959 | [-0.8003, -0.5959] | [-0.8199, -0.5745] | 0.0005 | 0.0007 | 0.0510 | 3.1595 | 0.0013 |
| F1 | hot_ratio | 11503 | -0.5221 | [-0.6177, -0.4299] | [-0.6272, -0.4172] | 0.0005 | 0.0007 | 0.0510 | 3.1836 | -0.0013 |
| F2 | hot_ratio | 11478 | -0.7172 | [-0.8179, -0.6142] | [-0.8503, -0.5987] | 0.0005 | 0.0007 | 0.0510 | 3.1562 | -0.0021 |

## What Could Not Be Checked / Limitations
- No archived live in-game NBA prop quotes are available locally; all historical and F3 prices are pregame. Therefore no executable live-market ROI or EDGE claim can be made.
- OT games excluded (188) to keep a clean 48-minute horizon; results apply to regulation games.
- Hazard covariates at future buckets are held at landmark values (static approximation); margin/fouls trajectories are not simulated. Re-entry hazard is player-level only and does not include team-lineup constraints.
- F3 folds train on short early-December windows and PBP coverage is partial (raw summary files cover 329 box games of 466 in 2026-27 through Dec 26).
- Historical real-vig consensus is a sportsbook consensus, not a Kalshi quote; its ROI diagnostic is non-executable.
- No maker-ROI claim is made; taker-only, spread<=0.05 F3, exact ceil fee.

## Next Branches (if no edge)
1. Live-quote evaluation: capture in-game Kalshi NBA prop asks around the first stoppage of Q4 and test the hazard forecast against live asks (requires live snapshots and fill simulation).
2. Joint lineup-state model: simulate all 10 on-court players with team-level substitution constraints and time-varying fouls/margin trajectories, plus hierarchical player-season shrinkage, and pre-register on a >=15-ET-date forward window.
