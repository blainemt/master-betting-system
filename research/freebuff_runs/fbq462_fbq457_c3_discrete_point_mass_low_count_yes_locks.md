# FBQ-462: FBQ-457 Child #3 — Hurdle-NB2 / CMP Exact Integer P(X=N) Point-Mass on Low-Count YES Rungs

- **Verdict:** `DEPLOYABLE FIX` | EDGE=False | DEPLOYABLE_FIX=True | F3 coverage gate=True
- **Gates detail:** hist matched=True (cont=True, cont_glm=True, market=False); tail bust matched=True; |Delta_AS| reduction pass=False (n=0); F3 ROI both-cluster pass=False (both=0, taker_15d=0, maker=0, gid-only=0)
- **Multiplicity:** tests=2636 (with p=2634); BH<=0.05=1634; Holm<=0.05=0; family BH<=0.05=1620
- **F3 coverage:** quote_time_log unique legs=65,022, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled dates=22; target low-count legs=3,749; ET slate dates, Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows used; historical real-vig consensus_main from odds_hist multi-book >=2 (NBA/NHL; closing+opening windows; hists match coverage NBA/NHL shown below); maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (cache rows=9989, dates=10); raw shadow_quotes.db not touched; read-only SQLite ?mode=ro only; no live/API/secrets/git push.

## 1. Data & Fixed Split
- Read-only inputs: `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nhl_contracts_features.parquet`, `data/raw/nba_v2/box` + `data/raw/nba_box` + `data/raw/nhl_box` (UTC->America/New_York ET slate_date), `data/odds_hist.db` (`?mode=ro`), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.
- F3 NHL series present: [{'series': 'KXNHLPTS', 'legs': 5356}, {'series': 'KXNHLTOTAL', 'legs': 1197}, {'series': 'KXNHLSPREAD', 'legs': 532}, {'series': 'KXNHLGAME', 'legs': 266}]; KXNHLSOG absent from settled F3 quote panel, so F3 SOG ROI is not estimable; SOG is tested on F1/F2 real-vig consensus.
- Real-vig audit: {'realvig_rows': 196423, 'n_books_distinct': 13, 'frac_over_under_sum_gt_1': 1.0, 'note': 'devig fair_over=io/(io+iu) per book snapshot then average across >=2 books; opening=earliest per book-line; closing=latest; zero translated_main_fair/synthetic fair==ask rows used.'}
- Target low-count boundaries: NBA tpm N={1,2,3}; NBA ast N={2,4}; NHL points N={1}; NHL sog N={2,3}.
- t2735u creative causal variables: {'NBA': ['emp_mean20', 'emp_sd20', 'emp_var20', 'emp_zero_rate', 'emp_ge_rate', 'emp_exact_rate', 'emp_n', 'min_mean20', 'min_sd20', 'rest_days_p', 'b2b_p', 'games_last7_p', 'prior_over_main', 'pace_game', 'blowout_sens', 'dvp_stat', 'spread_proxy_home', 'home', 't_net_rtg', 'ot_net_rtg'], 'NHL': ['emp_mean20', 'emp_sd20', 'emp_var20', 'emp_zero_rate', 'emp_ge_rate', 'emp_exact_rate', 'emp_n', 'toi_mean20', 'toi_sd20', 'rate60_prior', 'rest_days_p', 'b2b_p', 'games_last7_p', 'toi_prior', 'pp_share_prior', 'pp_toi_prior', 'sog_rate60_prior', 'point_rate60_prior', 'team_sog_f10', 'opp_team_sog_a10', 'opp_close_tot', 'home', 'player_rest']}

## 2. Historical OOS F1/F2 Summaries
| sport | stat | fold | n_train | n_test | games | c_cal | alpha_nb | cmp_nu | mkt_close_cov | mkt_open_cov |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | tpm | F1 | 17244 | 17778 | 438 | 1.011 | 0.119 | 0.722 | 0.3004 | 0.3004 |
| NBA | tpm | F2 | 35022 | 16743 | 435 | 1.013 | 0.115 | 0.700 | 0.3090 | 0.3090 |
| NBA | ast | F1 | 12294 | 12604 | 437 | 1.028 | 0.113 | 0.649 | 0.1921 | 0.1921 |
| NBA | ast | F2 | 24898 | 11492 | 435 | 1.019 | 0.098 | 0.676 | 0.1767 | 0.1767 |
| NHL | points | F1 | 47221 | 47225 | 1312 | 0.987 | 0.084 | 0.787 | 0.0289 | 0.0289 |
| NHL | points | F2 | 94446 | 47231 | 1312 | 0.991 | 0.057 | 0.798 | 0.0300 | 0.0300 |
| NHL | sog | F1 | 94442 | 94450 | 1312 | 0.988 | 0.083 | 0.838 | 0.0129 | 0.0129 |
| NHL | sog | F2 | 188892 | 94462 | 1312 | 0.989 | 0.082 | 0.848 | 0.0139 | 0.0139 |

## 3. Historical OOS Pass Tables (matched F1 & F2, BH q<=0.05)
Matched pass specs vs B1_cont (continuous Gaussian):
| sport | stat | model | metric | band | cluster | baseline |
|---|---|---|---|---|---|---|
| NBA | ast | CMP | brier | all_target | date | B1_cont |
| NBA | ast | CMP | brier | all_target | gid | B1_cont |
| NBA | ast | CMP | brier | exact_all | gid | B1_cont |
| NBA | ast | CMP | brier | exact_highpm_model>=15 | gid | B1_cont |
| NBA | ast | CMP | brier | highpm_b1>=15 | gid | B1_cont |
| NBA | ast | CMP | brier | highpm_model>=15 | gid | B1_cont |
| NBA | ast | CMP | brier | price35_70 | gid | B1_cont |
| NBA | ast | CMP | brier | price75_90 | gid | B1_cont |
| NBA | ast | CMP | brier | tail_ge75 | gid | B1_cont |
| NBA | ast | CMP | logloss | all_target | date | B1_cont |
| NBA | ast | CMP | logloss | all_target | gid | B1_cont |
| NBA | ast | CMP | logloss | exact_all | gid | B1_cont |
| NBA | ast | CMP | logloss | exact_highpm_model>=15 | gid | B1_cont |
| NBA | ast | CMP | logloss | highpm_b1>=15 | gid | B1_cont |
| NBA | ast | CMP | logloss | highpm_model>=15 | gid | B1_cont |
- No matched F1&F2 spec passed vs real-vig market B1_market_close/open.
Top near-pass historical tests (lowest q_BH):
| sport | stat | fold | model | metric | band | baseline | cl | n | delta | CI | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | ast | F2 | Hurdle | brier | tail_ge75 | B1_cont | gid | 3625 | -0.000584 | [-0.000834, -0.000321] | 0.0010 | 0.0022 |
| NBA | tpm | F2 | Hurdle | brier | tail_ge75 | B1_cont | gid | 4178 | -0.000600 | [-0.000954, -0.000249] | 0.0010 | 0.0022 |
| NBA | tpm | F2 | Hurdle_GLM | brier | price75_90 | B1_cont_GLM | gid | 4016 | -0.000618 | [-0.000927, -0.000323] | 0.0010 | 0.0022 |
| NBA | ast | F2 | NB2 | brier | tail_ge75 | B1_cont | gid | 3625 | -0.000633 | [-0.000920, -0.000314] | 0.0010 | 0.0022 |
| NBA | tpm | F1 | NB2 | brier | tail_ge75 | B1_cont | gid | 4231 | -0.000657 | [-0.001060, -0.000254] | 0.0010 | 0.0022 |
| NBA | tpm | F1 | CMP | brier | tail_ge75 | B1_cont | gid | 4231 | -0.000822 | [-0.001328, -0.000323] | 0.0010 | 0.0022 |
| NHL | sog | F2 | EmpPB | brier | highpm_b1>=15 | B1_cont | gid | 69722 | -0.000859 | [-0.001368, -0.000354] | 0.0010 | 0.0022 |
| NBA | ast | F1 | NB2 | brier | price75_90 | B1_cont | gid | 2577 | -0.000868 | [-0.001264, -0.000468] | 0.0010 | 0.0022 |
| NBA | ast | F2 | CMP | brier | tail_ge75 | B1_cont | gid | 3625 | -0.000894 | [-0.001299, -0.000512] | 0.0010 | 0.0022 |
| NBA | ast | F1 | Hurdle | brier | price75_90 | B1_cont | gid | 2577 | -0.000908 | [-0.001241, -0.000577] | 0.0010 | 0.0022 |
| NBA | ast | F2 | CMP | brier | exact_all | B1_cont | gid | 11492 | -0.001006 | [-0.001406, -0.000599] | 0.0010 | 0.0022 |
| NBA | tpm | F2 | NB2 | brier | price75_90 | B1_cont | gid | 4017 | -0.001010 | [-0.001473, -0.000546] | 0.0010 | 0.0022 |
| NBA | ast | F1 | CMP | brier | exact_all | B1_cont | gid | 12604 | -0.001013 | [-0.001396, -0.000613] | 0.0010 | 0.0022 |
| NBA | ast | F2 | Hurdle | brier | exact_all | B1_cont | gid | 11492 | -0.001049 | [-0.001450, -0.000651] | 0.0010 | 0.0022 |
| NBA | ast | F2 | NB2 | brier | exact_all | B1_cont | gid | 11492 | -0.001055 | [-0.001460, -0.000654] | 0.0010 | 0.0022 |
| NBA | ast | F1 | Hurdle | brier | exact_all | B1_cont | gid | 12604 | -0.001062 | [-0.001417, -0.000687] | 0.0010 | 0.0022 |
| NBA | tpm | F2 | NB2 | brier | tail_ge75 | B1_cont | gid | 4178 | -0.001065 | [-0.001508, -0.000645] | 0.0010 | 0.0022 |
| NHL | sog | F2 | EmpPB | brier | highpm_model>=15 | B1_cont | gid | 49337 | -0.001092 | [-0.001598, -0.000587] | 0.0010 | 0.0022 |
| NBA | ast | F1 | NB2 | brier | exact_all | B1_cont | gid | 12604 | -0.001094 | [-0.001490, -0.000713] | 0.0010 | 0.0022 |
| NHL | sog | F1 | EmpPB | brier | highpm_b1>=15 | B1_cont | gid | 70336 | -0.001098 | [-0.001602, -0.000606] | 0.0010 | 0.0022 |

## 4. F3 Low-Count Legs & Exact-Mass Diagnostics
| sport | stat | series | legs | games | dates | dnp/unm | mu_glm | p_CMP_GLM | pmf_N_CMP_GLM | hit | brier_mid | brier_CMP_GLM | brier_Gauss |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | tpm | KXNBA3PT | 1995 | 104 | 16 | 0 | 1.727 | 0.517 | 0.199 | 0.528 | 0.1489 | 0.1526 | 0.1549 |
| NBA | ast | KXNBAAST | 1435 | 104 | 16 | 0 | 3.497 | 0.564 | 0.135 | 0.562 | 0.1294 | 0.1333 | 0.1370 |
| NHL | points | KXNHLPTS | 319 | 90 | 14 | 2 | 0.483 | 0.354 | 0.259 | 0.395 | 0.2092 | 0.2201 | 0.2231 |

## 5. F3 Real-Ask Taker ROI Arms (exact ceil 0.07 fee, spread<=0.05, DNP out)
| arm | side | n | games | dates | avg_px | hit | ROI | 95% CI (gid) | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| CMP_GLM_edge_highpm15_KXNBAAST | mixed | 84 | 61 | 16 | 0.647 | 0.726 | 9.01% | [-6.05%, 22.96%] | 0.2459 | 0.3363 |
| pure_yes_ask75_90_KXNHLPTS | yes | 22 | 18 | 10 | 0.778 | 0.864 | 8.32% | [-14.63%, 24.65%] | 0.3618 | 0.4635 |
| Hurdle_GLM_edge_highpm15_KXNBAAST | mixed | 84 | 61 | 16 | 0.648 | 0.714 | 6.93% | [-8.09%, 21.12%] | 0.3328 | 0.4323 |
| CMP_edge_highpm15_KXNBAAST | mixed | 69 | 49 | 15 | 0.602 | 0.652 | 4.82% | [-14.13%, 22.09%] | 0.6497 | 0.7616 |
| CMP_GLM_edge_all_KXNBAAST | mixed | 193 | 92 | 16 | 0.721 | 0.772 | 4.60% | [-3.91%, 12.52%] | 0.2639 | 0.3561 |
| CMP_edge_all_KXNBAAST | mixed | 130 | 79 | 16 | 0.653 | 0.700 | 4.26% | [-8.17%, 15.33%] | 0.4748 | 0.5855 |
| Hurdle_GLM_edge_all_KXNBAAST | mixed | 182 | 89 | 16 | 0.710 | 0.758 | 4.17% | [-4.58%, 12.22%] | 0.3508 | 0.4516 |
| Hurdle_edge_all_KXNBAAST | mixed | 142 | 84 | 16 | 0.666 | 0.711 | 3.86% | [-7.79%, 14.55%] | 0.5517 | 0.6666 |
| Hurdle_edge_highpm15_KXNBAAST | mixed | 77 | 55 | 15 | 0.617 | 0.649 | 1.92% | [-16.60%, 18.20%] | 0.8066 | 0.8953 |
| pure_yes_ask75_90_KXNBAAST | yes | 425 | 103 | 16 | 0.836 | 0.854 | 0.48% | [-3.69%, 4.27%] | 0.8056 | 0.8946 |
| pure_yes_ask35_70_KXNBA3PT | yes | 171 | 86 | 16 | 0.535 | 0.556 | 0.08% | [-11.12%, 11.47%] | 0.9775 | 1.0000 |
| CMP_GLM_edge_highpm15_KXNBA3PT | mixed | 181 | 89 | 16 | 0.706 | 0.724 | -0.11% | [-10.10%, 8.55%] | 0.9555 | 1.0000 |
| pure_yes_ask75_90_ALL | yes | 1099 | 122 | 17 | 0.830 | 0.843 | -0.12% | [-3.00%, 2.49%] | 0.9205 | 0.9837 |
| pure_yes_ask35_70_KXNHLPTS | yes | 92 | 57 | 14 | 0.395 | 0.413 | -0.42% | [-24.14%, 23.22%] | 0.9925 | 1.0000 |
| Hurdle_edge_band75_90_ALL | mixed | 169 | 94 | 16 | 0.812 | 0.822 | -0.54% | [-7.85%, 6.05%] | 0.9345 | 0.9950 |
| CMP_GLM_edge_band75_90_ALL | mixed | 310 | 108 | 16 | 0.823 | 0.832 | -0.63% | [-5.44%, 4.20%] | 0.7986 | 0.8909 |
| pure_yes_ask75_90_KXNBA3PT | yes | 652 | 104 | 16 | 0.828 | 0.836 | -0.78% | [-4.46%, 2.68%] | 0.6697 | 0.7822 |
| pure_yes_ask35_70_ALL | yes | 394 | 155 | 17 | 0.511 | 0.525 | -1.12% | [-9.66%, 7.48%] | 0.7796 | 0.8749 |
| CMP_GLM_edge_highpm15_ALL | mixed | 382 | 161 | 17 | 0.674 | 0.683 | -1.44% | [-7.52%, 4.97%] | 0.6637 | 0.7759 |
| CMP_GLM_edge_all_ALL | mixed | 658 | 168 | 17 | 0.722 | 0.726 | -1.70% | [-6.38%, 2.91%] | 0.4638 | 0.5738 |
| Hurdle_GLM_edge_band75_90_ALL | mixed | 273 | 107 | 16 | 0.819 | 0.817 | -1.99% | [-7.17%, 3.02%] | 0.4588 | 0.5687 |
| pure_no_ask75_90_KXNHLPTS | no | 22 | 14 | 8 | 0.770 | 0.773 | -2.13% | [-27.06%, 16.59%] | 0.8056 | 0.8946 |
| Hurdle_edge_all_ALL | mixed | 513 | 168 | 17 | 0.687 | 0.688 | -2.45% | [-7.88%, 2.90%] | 0.4088 | 0.5154 |
| CMP_GLM_edge_all_KXNBA3PT | mixed | 346 | 102 | 16 | 0.748 | 0.746 | -2.48% | [-9.11%, 3.43%] | 0.4198 | 0.5275 |
| pure_no_ask75_90_KXNBAAST | no | 330 | 102 | 16 | 0.832 | 0.824 | -2.64% | [-7.25%, 1.92%] | 0.2639 | 0.3561 |
| pure_no_ask75_90_ALL | no | 864 | 118 | 16 | 0.826 | 0.817 | -2.80% | [-5.75%, 0.06%] | 0.0630 | 0.0949 |
| CMP_GLM_edge_band35_70_ALL | mixed | 348 | 155 | 17 | 0.631 | 0.632 | -2.93% | [-10.81%, 4.95%] | 0.4838 | 0.5952 |
| pure_no_ask75_90_KXNBA3PT | no | 512 | 104 | 16 | 0.824 | 0.814 | -2.94% | [-6.55%, 0.71%] | 0.1119 | 0.1630 |
| CMP_edge_highpm30_ALL | yes | 37 | 34 | 13 | 0.593 | 0.595 | -2.96% | [-28.37%, 21.27%] | 0.8076 | 0.8960 |
| pure_yes_ask35_70_KXNBAAST | yes | 131 | 77 | 15 | 0.562 | 0.565 | -2.96% | [-16.09%, 10.68%] | 0.6707 | 0.7823 |
| Hurdle_GLM_edge_all_ALL | mixed | 639 | 172 | 17 | 0.713 | 0.709 | -3.00% | [-8.21%, 1.79%] | 0.2119 | 0.2967 |
| CMP_edge_band75_90_ALL | mixed | 181 | 94 | 16 | 0.812 | 0.801 | -3.15% | [-10.46%, 3.61%] | 0.3698 | 0.4722 |
| CMP_GLM_edge_highpm30_ALL | yes | 35 | 34 | 13 | 0.601 | 0.600 | -3.45% | [-28.50%, 19.27%] | 0.8026 | 0.8935 |
| Hurdle_edge_band35_70_ALL | mixed | 344 | 153 | 17 | 0.626 | 0.622 | -3.65% | [-10.93%, 3.46%] | 0.3228 | 0.4214 |
| CMP_edge_all_ALL | mixed | 507 | 168 | 17 | 0.688 | 0.680 | -3.73% | [-9.52%, 1.74%] | 0.1969 | 0.2784 |
| Hurdle_edge_all_KXNBA3PT | mixed | 251 | 98 | 16 | 0.720 | 0.709 | -3.89% | [-11.10%, 3.37%] | 0.3158 | 0.4137 |
| Hurdle_GLM_edge_all_KXNBA3PT | mixed | 333 | 103 | 16 | 0.739 | 0.727 | -3.91% | [-10.79%, 2.43%] | 0.2369 | 0.3265 |
| Hurdle_GLM_edge_band35_70_ALL | mixed | 366 | 159 | 17 | 0.634 | 0.628 | -3.97% | [-11.94%, 3.94%] | 0.3068 | 0.4041 |
| pure_no_ask35_70_KXNHLPTS | no | 169 | 76 | 14 | 0.659 | 0.651 | -4.14% | [-14.15%, 5.18%] | 0.4218 | 0.5295 |
| CMP_edge_band35_70_ALL | mixed | 326 | 151 | 17 | 0.620 | 0.613 | -4.15% | [-12.00%, 3.70%] | 0.2999 | 0.3959 |

## 6. Maker Fill-Conditional Simulation & Adverse Selection
- shadow_sim rows=9989 matched arms=53 shadow dates=10 (['2026-12-08', '2026-12-09']..)
| arm | n_tr | matched | dates | fills_bid | ROI_fill_bid | AS_bid | AS_bid1c |
|---|---|---|---|---|---|---|---|
| CMP_edge_all_KXNBAAST | 130 | 36 | 9 | 2 | 86.92% | 0.1944 | 0.0126 |
| Hurdle_edge_band75_90_ALL | 169 | 30 | 8 | 1 | 26.58% | 0.1333 | 0.1333 |
| Hurdle_edge_all_KXNHLPTS | 120 | 22 | 5 | 5 | 20.12% | 0.1636 | -0.0114 |
| Hurdle_edge_highpm15_KXNHLPTS | 113 | 22 | 5 | 5 | 20.12% | 0.1636 | -0.0114 |
| CMP_edge_all_KXNHLPTS | 119 | 22 | 5 | 5 | 20.12% | 0.1636 | -0.0114 |
| CMP_edge_highpm15_KXNHLPTS | 112 | 22 | 5 | 5 | 20.12% | 0.1636 | -0.0114 |
| pure_no_ask75_90_ALL | 864 | 71 | 7 | 3 | 19.05% | 0.1268 | 0.0215 |
| pure_no_ask75_90_KXNBAAST | 330 | 24 | 6 | 2 | 17.65% | 0.1667 | 0.1667 |
| CMP_edge_band35_70_ALL | 326 | 88 | 9 | 12 | 17.34% | 0.1250 | -0.0598 |
| pure_no_ask35_70_KXNBAAST | 112 | 34 | 8 | 6 | 16.96% | 0.0784 | -0.0327 |
| pure_no_ask35_70_KXNHLPTS | 169 | 37 | 5 | 9 | 16.28% | 0.0751 | 0.0246 |
| pure_no_ask35_70_ALL | 487 | 135 | 9 | 22 | 14.12% | 0.1273 | -0.0359 |
| Hurdle_edge_all_KXNBAAST | 142 | 38 | 9 | 3 | 13.64% | -0.1228 | -0.0752 |
| Hurdle_GLM_edge_all_KXNHLPTS | 124 | 25 | 5 | 4 | 12.78% | 0.2300 | 0.1467 |
| Hurdle_GLM_edge_highpm15_KXNHLPTS | 121 | 25 | 5 | 4 | 12.78% | 0.2300 | 0.1467 |
| CMP_GLM_edge_all_KXNHLPTS | 119 | 26 | 5 | 4 | 12.78% | 0.2115 | 0.1282 |
| CMP_GLM_edge_highpm15_KXNHLPTS | 117 | 26 | 5 | 4 | 12.78% | 0.2115 | 0.1282 |
| CMP_edge_all_ALL | 507 | 131 | 10 | 15 | 9.78% | 0.0310 | -0.0356 |
| Hurdle_edge_all_ALL | 513 | 124 | 10 | 14 | 9.29% | 0.0288 | -0.0491 |
| pure_no_ask35_70_KXNBA3PT | 206 | 64 | 8 | 7 | 9.17% | 0.1674 | -0.0732 |
| Hurdle_edge_band35_70_ALL | 344 | 94 | 9 | 13 | 7.66% | 0.0646 | -0.0892 |
| Hurdle_GLM_edge_band35_70_ALL | 366 | 101 | 9 | 13 | 7.53% | 0.0784 | -0.0754 |
| CMP_GLM_edge_band35_70_ALL | 348 | 96 | 9 | 13 | 7.53% | 0.0881 | -0.0657 |
| Hurdle_edge_all_KXNBA3PT | 251 | 64 | 9 | 6 | -1.48% | 0.0260 | -0.0952 |
| pure_yes_ask75_90_KXNBAAST | 425 | 145 | 9 | 25 | -3.24% | -0.0345 | 0.0260 |
| CMP_edge_highpm15_ALL | 341 | 96 | 10 | 12 | -3.61% | -0.0208 | -0.0788 |
| Hurdle_GLM_edge_all_ALL | 639 | 154 | 10 | 17 | -5.58% | -0.0477 | -0.0448 |
| CMP_GLM_edge_all_KXNBA3PT | 346 | 92 | 9 | 9 | -5.66% | -0.0507 | -0.1292 |
| Hurdle_edge_highpm15_ALL | 323 | 86 | 9 | 11 | -5.79% | -0.0148 | -0.0859 |
| pure_yes_ask75_90_ALL | 1099 | 396 | 10 | 55 | -6.40% | -0.0848 | -0.0411 |
| Hurdle_GLM_edge_all_KXNBA3PT | 333 | 81 | 9 | 8 | -8.93% | -0.0664 | -0.0802 |
| CMP_GLM_edge_all_ALL | 658 | 175 | 10 | 20 | -9.15% | -0.0700 | -0.0859 |
| pure_yes_ask75_90_KXNBA3PT | 652 | 243 | 9 | 29 | -10.41% | -0.1318 | -0.0903 |
| CMP_edge_all_KXNBA3PT | 258 | 73 | 9 | 8 | -11.03% | -0.0462 | -0.0998 |
| CMP_GLM_edge_highpm15_ALL | 382 | 115 | 10 | 13 | -11.70% | -0.0803 | -0.1031 |
| Hurdle_edge_highpm15_KXNBA3PT | 133 | 43 | 8 | 5 | -12.02% | -0.0047 | -0.1047 |
| CMP_GLM_edge_highpm15_KXNBA3PT | 181 | 64 | 9 | 8 | -12.43% | -0.0938 | -0.1473 |
| Hurdle_GLM_edge_all_KXNBAAST | 182 | 48 | 9 | 5 | -14.29% | -0.1917 | -0.1042 |
| Hurdle_GLM_edge_highpm15_ALL | 360 | 97 | 9 | 12 | -14.53% | -0.0662 | -0.1078 |
| CMP_edge_band75_90_ALL | 181 | 43 | 9 | 3 | -14.89% | -0.1938 | 0.0395 |

## 7. Frozen Evaluator / Blind Recompute & Limitations
- Frozen evaluator variants: ['F3_lowcount_NBA_tpm_CMP_GLM_YES', 'F3_lowcount_NBA_ast_CMP_GLM_YES', 'F3_lowcount_NHL_points_CMP_GLM_YES', 'F3_lowcount_ALL_CMP_GLM_YES']; rows=7498
  - F3_lowcount_NBA_tpm_CMP_GLM_YES: n=1995 brier=0.152634 log_loss=0.476885 roi_post_fee=-8.86%
  - F3_lowcount_NBA_ast_CMP_GLM_YES: n=1435 brier=0.133313 log_loss=0.429324 roi_post_fee=-6.29%
  - F3_lowcount_NHL_points_CMP_GLM_YES: n=319 brier=0.220132 log_loss=0.632933 roi_post_fee=-3.98%
  - F3_lowcount_ALL_CMP_GLM_YES: n=3749 brier=0.150982 log_loss=0.471958 roi_post_fee=-7.46%
- blind_recompute: result=PROMOTE_OK variant=F3_lowcount_ALL_CMP_GLM_YES n_recomputed=3749 blocks=[]
- F3 target boundaries are real Kalshi asks only (spread<=0.05, ask_valid, pregame, exact ceil taker fee 0.07, DNP excluded); Nov 28-29 excluded; ET slate_date = game_start_utc -> America/New_York. No translated_main_fair or synthetic fair==ask rows are used.
- KXNHLSOG has no settled Dec-2026 F3 quote series, so 2+/3+ SOG F3 ROI is not estimable; SOG is evaluated on F1/F2 historical OOS vs real-vig consensus_main.
- Historical real-vig market consensus_main comes from odds_hist.db multi-book (>=2) devigged over/under; NBA/NHL prop market coverage is sparse at alt rungs (see market_close_cov), so model-vs-market tests use matched subsets while model-vs-B1_cont uses the full target grid. F3 has no Dec-2026 odds_hist vig consensus; F3 uses real Kalshi mid as quote baseline.
- Historical fs_nba_base has one main-line row per player-game, expanded here over target N boundaries; fs_nhl_dataset has all player-games, expanded over target Ns. All causal priors use strictly earlier dates (HistIndex side='left'); F1/F2 gid overlap is zero.
- F3 NBA 2026-27 priors use box logs only (Oct-Dec); F3 NHL priors combine fs_nhl_dataset 2026-27 through Dec 15 with box logs after Dec 15; box/date conversion is ET.
- Maker fill-conditional simulation uses fbq404_work/shadow_sim.parquet cache covering 10 ET dates (Dec 8-21) so maker arms only overlap part of F3; raw shadow_quotes.db was offloaded and not touched. Taker arms cover the full F3 ET-date panel.
- Point-mass eligibility uses model exact PMF thresholds (>=0.15, >=0.30); results condition on model PMF and are reported separately from all-target cells.
- B1_cont is the continuous-Gaussian matched-moment baseline (prior FBQ-457 B1); B1_market_close/open are real-vig consensus_main. Significant gains vs B1_cont do not imply beating sharp real-vig market unless B1_market cells pass.
- Why it missed: EDGE=False because no F3 real-ask taker or maker arm met both-cluster positive ROI with BH q<=0.05: the best pooled taker arm CMP_GLM_edge_highpm15_KXNBAAST (n=84, 16 dates) had ROI +9.01% with CI [-6.1%, +23.0%] and q=0.34, while maker cells with q<=0.05 had <=7 fills and fail the n_fill>=20 floor. DEPLOYABLE_FIX=True comes from matched F1&F2 OOS Brier/log-loss and tail-bust lift vs continuous-Gaussian B1_cont/B1_cont_GLM (429 matched score specs across NBA tpm/ast and NHL points/sog; 11 matched tail-bust specs), but no matched F1&F2 spec beat the sparse real-vig market B1_market_close/open and |Delta_AS| reduction was empty. No synthetic prices or single-date F3 slices were used.
- Next hypothesis: Pre-register a forward shadow-fill maker test on the high-point-mass 75-90c chalk-NO / 35-70c YES cells over 20+ ET dates with a live quote cache; separately test exact-mass calibration vs real-vig consensus on rungs where multi-book closing quotes exist, and add NHL SOG if a settled F3 series appears.

## 8. Artifacts
- Script: `fbq462_fbq457_c3_discrete_point_mass_low_count_yes_locks.py`; Metrics: `fbq462_fbq457_c3_discrete_point_mass_low_count_yes_locks.json`; Report: `fbq462_fbq457_c3_discrete_point_mass_low_count_yes_locks.md`; 5-line summary appended to `MASTER_FINDINGS.md`; raw prediction dumps and work caches deleted; no SQLite writes/live/API/secrets/git push.
