# FBQ-511: Rim-Protector OUT & Live Q1/Q2 Foul-Vacuum Conditional SGP Copula
Generated: 2026-12-25T01:34:39.548782-05:00 | Seed: 5112026 | B=2000 | Verdict: **NO EDGE**

## Objective & Hypothesis
- Conditional upper-tail correlation (Gaussian/Student-t/Gumbel copula) between opposing Paint-Scorer PTS-YES, opposing Big REB-YES, and Opponent Team Total OVER should jump when the primary rim protector is OUT vs IN, creating positive joint-probability lift vs independent product and vs empirical Kalshi RFQ cut.
- Live Q1/Q2 2-foul/3-foul rim-protector benching should create an in-game rim-protection vacuum not reflected in pregame lines.

## Data & Fixed Split
- Historical F1/F2 (real-vig `consensus_main` only; translated_main_fair used=0): NBA pts/reb YES featured rows=37,609; by season={'2023-24': 12303, '2024-25': 12896, '2025-26': 12410}; fair==ask rate=0.000000.
- Historical game-level triples: team-games=2,456 over 1,234 games, rim_out rate=0.230; third leg is team-total OVER vs pre-registered trailing-10 team-points mean rounded to 0.5, baseline probability from the same normal prior (real team-total market close is absent from historical feeds).
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl` / box final scores): quote files=492, quote rows=2,951,200; Dec ET settled dates=19, valid settled ticker-sides=57,444; NBA PTS/REB tickers=7,374 across 16 ET dates; featured player-leg rows=7,283 over 16 ET dates; KXNBATOTAL main-line games=104 over 16 ET dates.
- Forward-leg coverage audit: Dec-2026 all-sport legs=24,064 over 16 ET dates; NBA legs=7,280 over 15 ET dates; coverage gate=True.
- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Strict chronology; Nov 28-29 excluded; ET slate_date from UTC->America/New_York everywhere.

## Empirical Conditional Correlation (Rim-Protector OUT vs IN)
- Hist PAIR|y1-y2: r_hi=-0.0047 (n=565), r_lo=0.0272 (n=1891), delta_r=-0.0319 CI_gid=[-0.1267, 0.0595].
- Hist TRIPLE|y1-y3: r_hi=0.0613 (n=565), r_lo=0.1353 (n=1891), delta_r=-0.0740 CI_gid=[-0.1649, 0.0170].
- Hist TRIPLE|y2-y3: r_hi=-0.0233 (n=565), r_lo=0.0321 (n=1891), delta_r=-0.0554 CI_gid=[-0.1554, 0.0398].
- F3 PAIR|y1-y2: r_hi=-0.2477 (n=21), r_lo=0.0044 (n=187), delta_r=-0.2522 CI_gid=[-0.6826, 0.2399].
- F3 TRIPLE|y1-y3: r_hi=-0.0278 (n=21), r_lo=0.1539 (n=187), delta_r=-0.1817 CI_gid=[-0.6234, 0.2744].
- F3 TRIPLE|y2-y3: r_hi=-0.1376 (n=21), r_lo=-0.0107 (n=187), delta_r=-0.1269 CI_gid=[-0.5863, 0.3276].

## Copula Fits and F1/F2 OOS Joint Probability vs B1_market_close
| Fold | Scope | Model | n | B1 Brier | Model Brier | dBrier | CI_gid | CI_date | dLL | q_BH(Brier) |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|
| F1 | PAIR | gauss | 833 | 0.1792 | 0.1790 | -0.0002 | [-0.0012, 0.0007] | [-0.0012, 0.0008] | -0.0005 | 1.0000 |
| F1 | PAIR | t | 833 | 0.1792 | 0.1793 | 0.0000 | [-0.0013, 0.0014] | [-0.0014, 0.0015] | 0.0002 | 1.0000 |
| F1 | PAIR | gumbel | 833 | 0.1792 | 0.1793 | 0.0001 | [-0.0008, 0.0011] | [-0.0009, 0.0012] | 0.0005 | 1.0000 |
| F1 | TRIPLE | gauss | 833 | 0.1079 | 0.1077 | -0.0002 | [-0.0006, 0.0001] | [-0.0006, 0.0001] | -0.0012 | 1.0000 |
| F1 | TRIPLE | t | 833 | 0.1079 | 0.1078 | -0.0001 | [-0.0007, 0.0005] | [-0.0007, 0.0004] | -0.0008 | 1.0000 |
| F1 | TRIPLE | gumbel | 833 | 0.1079 | 0.1211 | 0.0131 | [0.0078, 0.0179] | [0.0083, 0.0181] | 0.0424 | 1.0000 |
| F2 | PAIR | gauss | 818 | 0.1835 | 0.1838 | 0.0003 | [-0.0004, 0.0009] | [-0.0004, 0.0009] | 0.0007 | 1.0000 |
| F2 | PAIR | t | 818 | 0.1835 | 0.1842 | 0.0006 | [-0.0003, 0.0016] | [-0.0004, 0.0016] | 0.0017 | 1.0000 |
| F2 | PAIR | gumbel | 818 | 0.1835 | 0.1838 | 0.0003 | [-0.0004, 0.0009] | [-0.0004, 0.0008] | 0.0007 | 1.0000 |
| F2 | TRIPLE | gauss | 818 | 0.1100 | 0.1101 | 0.0001 | [-0.0001, 0.0003] | [-0.0001, 0.0003] | 0.0004 | 1.0000 |
| F2 | TRIPLE | t | 818 | 0.1100 | 0.1101 | 0.0000 | [-0.0003, 0.0004] | [-0.0003, 0.0004] | 0.0002 | 1.0000 |
| F2 | TRIPLE | gumbel | 818 | 0.1100 | 0.1226 | 0.0125 | [0.0075, 0.0178] | [0.0071, 0.0180] | 0.0396 | 1.0000 |

## F3 Dec-2026 Real Kalshi ROI (real asks, exact ceil taker fees, cluster bootstrap)
| Cell | n | dates | hit | mean ask | mean mid | ROI | CI_gid | CI_date | q_BH |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| ALL_MAIN_35_70 | 503 | 16 | 0.485 | 0.506 | 0.499 | -7.81% | [-16.6%, +0.9%] | [-17.6%, +1.0%] | 1.0000 |
| ALL_MAIN_35_70_EDGE | 62 | 13 | 0.500 | 0.638 | 0.631 | -23.96% | [-40.9%, -6.1%] | [-34.4%, -10.2%] | - |
| SELECTED_PAINT_BIG | 118 | 14 | 0.432 | 0.506 | 0.500 | -17.87% | [-34.2%, -2.0%] | [-36.6%, -1.8%] | 1.0000 |
| SELECTED_PAINT_BIG_EDGE | 23 | 9 | 0.478 | 0.641 | 0.635 | -27.68% | [-56.8%, +0.6%] | [-48.9%, -5.3%] | - |
| SEL_RIM_OUT | 14 | 5 | 0.571 | 0.487 | 0.481 | +12.68% | [-29.7%, +61.3%] | [-24.5%, +48.0%] | 1.0000 |
| SEL_RIM_OUT_EDGE | 1 | 1 | 0.000 | 0.700 | 0.695 | -100.00% | - | - | - |
| SEL_RIM_IN | 104 | 14 | 0.413 | 0.509 | 0.502 | -21.82% | [-38.8%, -3.5%] | [-41.8%, -1.6%] | 1.0000 |
| SEL_RIM_IN_EDGE | 22 | 9 | 0.500 | 0.639 | 0.632 | -24.09% | [-53.3%, +4.1%] | [-45.2%, +3.6%] | - |
| SEL_FV_ACTIVE | 9 | 4 | 0.444 | 0.528 | 0.522 | -18.86% | [-60.0%, +16.7%] | [-35.9%, +11.1%] | - |
| SEL_FV_ACTIVE_EDGE | 2 | 1 | 0.500 | 0.585 | 0.580 | -17.36% | - | - | - |
| SEL_FV_CONTROL | 109 | 14 | 0.431 | 0.504 | 0.498 | -17.79% | [-35.7%, -0.3%] | [-38.1%, -1.0%] | 1.0000 |
| SEL_FV_CONTROL_EDGE | 21 | 9 | 0.476 | 0.647 | 0.640 | -28.57% | [-57.3%, -0.4%] | [-51.0%, -4.1%] | - |

### F3 KXNBATOTAL Real-Ask Pregame Diagnostic (trigger happens in-game; stale-pregame diagnostic only)
| Cell | n | dates | hit | mean ask | mean mid | ROI | CI_gid | CI_date | q_BH |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| TOTAL_ALL_MAIN | 104 | 16 | 0.558 | 0.508 | 0.502 | +5.70% | [-12.5%, +24.0%] | [-8.3%, +18.0%] | 1.0000 |
| TOTAL_FV_TRIGGER | 21 | 12 | 0.667 | 0.506 | 0.500 | +26.70% | [-10.2%, +63.3%] | [-10.5%, +55.4%] | 1.0000 |
| TOTAL_FV_CONTROL | 83 | 15 | 0.530 | 0.508 | 0.502 | +0.41% | [-20.1%, +19.2%] | [-14.3%, +12.0%] | 1.0000 |

## Live Q1/Q2 Foul-Vacuum Empirical Results
- **F2_2025_26_OOS** team-games=1,856, games=1,157, dates=165, trigger rates={'fv2_q1': 0.08512931034482758, 'fv2_h1': 0.32004310344827586, 'fv3_h1': 0.08135775862068965, 'fv_any': 0.13038793103448276}:
  - fv2_q1: opp_pts: d=1.384 CI=[-0.610, 3.438]; opp_h2_pts: d=0.961 CI=[-0.461, 2.368]; game_total: d=1.143 CI=[-2.040, 4.307]; opp_total_over_prior: d=-0.023 CI=[-0.107, 0.060]; game_total_over_prior: d=-0.006 CI=[-0.090, 0.079]
  - fv3_h1: opp_pts: d=0.109 CI=[-1.993, 2.387]; opp_h2_pts: d=-1.279 CI=[-2.647, 0.096]; game_total: d=-0.320 CI=[-3.506, 2.965]; opp_total_over_prior: d=-0.059 CI=[-0.142, 0.030]; game_total_over_prior: d=-0.035 CI=[-0.117, 0.050]
  - fv2_h1: opp_pts: d=0.057 CI=[-1.202, 1.319]; opp_h2_pts: d=-0.516 CI=[-1.375, 0.340]; game_total: d=-0.131 CI=[-2.062, 1.825]; opp_total_over_prior: d=-0.024 CI=[-0.071, 0.026]; game_total_over_prior: d=-0.035 CI=[-0.083, 0.014]
  - fv_any: opp_pts: d=0.792 CI=[-0.874, 2.463]; opp_h2_pts: d=-0.084 CI=[-1.179, 1.018]; game_total: d=0.571 CI=[-1.986, 3.104]; opp_total_over_prior: d=-0.021 CI=[-0.087, 0.045]; game_total_over_prior: d=-0.018 CI=[-0.086, 0.044]
- **F3_2026_27_Oct_Dec** team-games=518, games=323, dates=48, trigger rates={'fv2_q1': 0.07528957528957529, 'fv2_h1': 0.35714285714285715, 'fv3_h1': 0.12548262548262548, 'fv_any': 0.16216216216216217}:
  - fv2_q1: opp_pts: d=0.213 CI=[-3.460, 4.036]; opp_h2_pts: d=-0.476 CI=[-3.176, 2.299]; game_total: d=1.300 CI=[-4.749, 7.605]; opp_total_over_prior: d=-0.068 CI=[-0.256, 0.131]; game_total_over_prior: d=0.082 CI=[-0.108, 0.270]
  - fv3_h1: opp_pts: d=-1.329 CI=[-4.212, 1.775]; opp_h2_pts: d=-1.283 CI=[-3.330, 0.766]; game_total: d=-2.443 CI=[-7.609, 2.857]; opp_total_over_prior: d=-0.046 CI=[-0.197, 0.104]; game_total_over_prior: d=0.015 CI=[-0.133, 0.152]
  - fv2_h1: opp_pts: d=-0.389 CI=[-2.701, 1.813]; opp_h2_pts: d=-0.016 CI=[-1.638, 1.520]; game_total: d=2.642 CI=[-1.061, 6.424]; opp_total_over_prior: d=0.009 CI=[-0.087, 0.108]; game_total_over_prior: d=0.083 CI=[-0.014, 0.179]
  - fv_any: opp_pts: d=-0.215 CI=[-2.898, 2.608]; opp_h2_pts: d=-0.457 CI=[-2.348, 1.421]; game_total: d=-0.532 CI=[-5.156, 4.166]; opp_total_over_prior: d=-0.039 CI=[-0.168, 0.094]; game_total_over_prior: d=0.041 CI=[-0.095, 0.166]

## RFQ Haircut Benchmark (data/real_kalshi_combos.jsonl read-only)
- All Kalshi combo rows with prod_ask/yes_price: n=63, median yes/prod=1.752, p25=1.147, p75=3.201.
- NBA-leg combos: n=47, median yes/prod=1.978, p25=1.172, p75=3.555, frac>1=0.894.

## Maker Simulation (shadow_sim.parquet via maker_fill_simulator.py)
- Shadow cache rows=9,989; NBA PTS/REB YES matched rows=1,586; dates=9; DNP excluded=0; unmatched=0.
| Cell | fill | n | n_fill | y_fill | adverse_vs_all | ROI_fill_ceil | CI_gid | CI_date |
|---|---|---:|---:|---:|---:|---:|---|---|
| ALL_YES | bid | 1586 | 319 | 0.596 | 0.0382 | -2.91% | [-11.7%, +5.2%] | [-12.6%, +3.0%] |
| ALL_YES | bid1c | 1586 | 540 | 0.585 | 0.0278 | -2.74% | [-9.1%, +3.5%] | [-8.8%, +3.0%] |
| MAIN_35_70 | bid | 159 | 41 | 0.415 | -0.0382 | -16.58% | [-56.2%, +26.9%] | [-61.4%, +58.0%] |
| MAIN_35_70 | bid1c | 159 | 64 | 0.406 | -0.0466 | -16.18% | [-46.8%, +16.7%] | [-48.7%, +40.4%] |
| ALT_75_89 | bid | 338 | 82 | 0.829 | 0.0068 | -0.85% | [-12.3%, +8.6%] | [-9.3%, +6.6%] |
| ALT_75_89 | bid1c | 338 | 128 | 0.828 | 0.0056 | -1.49% | [-9.5%, +6.1%] | [-8.6%, +5.3%] |
| RIM_OUT | bid | 126 | 22 | 0.545 | -0.0180 | -6.18% | [-36.1%, +31.6%] | [-32.1%, +32.1%] |
| RIM_OUT | bid1c | 126 | 42 | 0.524 | -0.0397 | -3.93% | [-22.0%, +10.2%] | [-13.7%, +7.5%] |
| RIM_OUT_FOUL_BACKUP | bid | 78 | 13 | 0.538 | -0.0641 | -20.81% | [-51.2%, +27.1%] | [-37.2%, +18.6%] |
| RIM_OUT_FOUL_BACKUP | bid1c | 78 | 25 | 0.520 | -0.0826 | -7.01% | [-30.4%, +20.3%] | [-15.3%, +11.0%] |
| HIGH_FOULDRAW | bid | 214 | 42 | 0.595 | 0.0111 | +5.44% | [-20.6%, +33.2%] | [-22.9%, +23.3%] |
| HIGH_FOULDRAW | bid1c | 214 | 69 | 0.594 | 0.0101 | +2.76% | [-12.3%, +20.0%] | [-13.7%, +12.9%] |
| RIM_OUT_STRESS | bid | 78 | 13 | 0.538 | -0.0641 | -20.81% | [-59.7%, +25.3%] | [-37.7%, +16.3%] |
| RIM_OUT_STRESS | bid1c | 78 | 25 | 0.520 | -0.0826 | -7.01% | [-33.1%, +19.2%] | [-15.3%, +11.0%] |

## Multiplicity, Pass/Fail Gate and Verdict
- Formal tests=60; BH q<=0.05=0; Holm q<=0.05=0; B=2000 gid/ET-date clustered bootstrap.
- Coverage gate=True; EDGE cells=[]; DEPLOYABLE_FIX cells=[]; F3 ROI pass cells=[].
  - PAIR|gauss: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False.
  - PAIR|t: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False.
  - PAIR|gumbel: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False.
  - TRIPLE|gauss: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False.
  - TRIPLE|t: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False.
  - TRIPLE|gumbel: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False.
  - SEL_RIM_OUT: F3_roi_pass=False.
  - SEL_FV_ACTIVE: F3_roi_pass=False.
  - SEL_RIM_IN: F3_roi_pass=False.
  - SEL_FV_CONTROL: F3_roi_pass=False.
  - ALL_MAIN_35_70: F3_roi_pass=False.
  - SELECTED_PAINT_BIG: F3_roi_pass=False.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## Why It Missed / Next Testable Mechanism
- Primary Gaussian copula OOS: F1/F2 joint Brier/log-loss did not clear the B1_market_close gate; empirical correlation lift (if any) was small relative to the ~2x NBA Kalshi RFQ correlation haircut and to vig/fees.
- Live Q1/Q2 foul-vacuum trigger is measured from play-by-play (2025-26 slim summaries and 2026-27 raw summaries); quote_time_log has zero live in-game Kalshi quotes (all pregame=True, min minutes_to_tip 16.7), so the live execution test can only be a stale-pregame diagnostic, not an executable live-ask ROI claim.
- Next testable mechanism: acquire live in-game Kalshi KXNBATOTAL/PTS/REB quotes at the moment a rim protector reaches 2 fouls in Q1 or 3 fouls by halftime, and test a live market-order / maker entry against the pregame line with the same guardrail-3 fill simulator.

## Limitations
- Historical team-total over uses a prior-mean proxy line (real team-total market data are absent historically); F3 real market aggregate is KXNBATOTAL (game total), not a team total. The third-leg baseline is therefore a statistical prior in F1/F2 and a real Kalshi mid in F3.
- Student-t copula uses common-random-numbers MC at Gaussian-fitted correlation; Gumbel assumes positive upper-tail dependence only.
- Play-by-play summaries are available for 2025-26 (slim) and Oct-Dec 2026-27 (raw); 2023-24 and 2024-25 lack play-by-play, so live foul-vacuum cannot be validated on F1.
- Shadow maker simulation covers NBA PTS/REB YES only (shadow_sim.parquet has no KXNBATOTAL series) and 9 shadow dates; diagnostic only.

## Artifacts and Compliance
- Artifacts: `fbq511_fbq492_c1_rim_protector_out_foul_vacuum_sgp_copula.py`, `fbq511_fbq492_c1_rim_protector_out_foul_vacuum_sgp_copula.json`, `fbq511_fbq492_c1_rim_protector_out_foul_vacuum_sgp_copula.md`; 5-line summary appended to `MASTER_FINDINGS.md` only if verify passes.
- Inputs read-only: fs_parlay_legs.parquet, fs_parlay_forward_legs.parquet, data/nba_factors/*, data/raw/nba_box, data/raw/nba_v2/box, data/raw/nba_v2/summary, data/nba_factors/summary_slim, research/model_continuous/quote_time_log, research/forward_tracker/results.jsonl, fbq404_work/shadow_sim.parquet, maker_fill_simulator.py, data/real_kalshi_combos.jsonl. data/odds_hist.db not opened.
- Frozen evaluator on primary F3 panel: n=1536, brier_model=0.1684, brier_market=0.1673, log_loss=0.5138; blind_recompute=PROMOTE_OK (n_recomputed=1536).
- translated_main_fair rows used=0; ET slate_date joins; Nov 28-29 excluded; DNP excluded; temp prediction dumps deleted; no live wiring, bets, APIs, secrets, DB writes, git commit/push.
