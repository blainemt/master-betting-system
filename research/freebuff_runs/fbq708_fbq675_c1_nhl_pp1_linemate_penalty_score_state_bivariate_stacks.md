# FBQ-708 — FBQ-675/690 Child #1: NHL 5V5 & PP1 Linemate Joint Co-Scoring Stacks Under Opponent Penalty Rate & Score Effects

- Study: **FBQ-708**; generated: 2026-12-26 12:18:40.864252-05:00; seed: 7082026; bootstrap B: 2000.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- Scope: research only; read-only derived inputs + read-only SQLite audit; zero bets/API/secrets/live wiring; no git commit/push.

## 1. Method & guardrails
- **Hypothesis:** joint NHL PP1 linemate pairs co-scoring (PTS>=1 line 0.5 / SOG>=3 line 2.5) via bivariate NB2 marginals + Gumbel upper-tail copula conditioned on strictly prior opponent penalty-taken rate, PP1 shared TOI/share, and trailing-team empty-net / score effects.
- **Pair definition:** both players strictly prior `pp_share_prior >= 0.25` on the same team-game (**PP1**); forward-forward slice **PP1_F**; all same-team pairs reported as **ALL_PAIRS** diagnostic. Thresholds: PTS>=1 (line 0.5), SOG>=3 (line 2.5).
- **Marginals:** NB2 count GLM (log link) on strictly prior usage/rate/context features, fitted separately per training season and stat; `P(Y>=k)` from the NB2 CDF. **Dependence:** Gumbel copula `C(F_A(k-1), F_B(k-1); theta)`, `theta(x)=1+softplus(w0+Z@w)`; arms `M_INDEP_NB2`, `M_GUMBEL_CONST`, `M_GUMBEL_BASE`, `M_GUMBEL_CRE1/2/3`, `M_GUMBEL_CRE_ALL`, `M_MKT_GUMBEL` (market marginals + Gumbel, strongest counterargument arm).
- **Creative variables (local PBP cache, strictly prior rolling-10, merge_asof strictly before tip):** `cre_pp1_x_opp_pen = pp1_share_min * pbp_opp_pens_prior10`; `cre_pp1_x_trail_surge = pp1_share_min * pbp_trail_sog_surge`; `cre_pp1_x_pp_shot_share = pp1_toi_min * pbp_pp_sog_share_prior10`. Base features: `pp1_share_min, pp1_toi_min, pbp_opp_pens_prior10, pbp_trail_sog_surge, trail_script, is_dog, opp_pens_prior10`.
- **Fixed chronological WF:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit Dec-2026 real Kalshi KXNHLPTS asks trained on 2023-24..2025-26. Zero gid overlap across folds; Nov 28-29 excluded.
- **CoS-064 Guardrail 1:** `translated_main_fair` rows used = **0**; F1/F2 use real-vig multi-book consensus `market_p` (`fs_nhl_contracts_features`, books>=2); F3 uses real Kalshi KXNHLPTS asks (spread<=0.05 both sides, DNP/unmatched excluded) with exact ceil taker fee `ceil(7*p*(1-p)*100)/100`. KXNHLSOG has zero Dec-2026 quote/results rows; F3 SOG is structurally unavailable.
- **CoS-064 Guardrail 2:** ET `slate_date` joins everywhere (UTC -> America/New_York); `pf_slate_date_mismatch=0`, `f3_date_mismatch=0`.
- **CoS-064 Guardrail 3:** maker diagnostic runs `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (strict min ask<=L at bid / bid+1c); zero maker ROI/EDGE claims.

## 2. Data & coverage
- **Historical real-vig contracts:** `{"contracts_rows_23_26": 10149, "nov_28_29_excluded": 100, "books_lt2_excluded": 600, "ask_vig_fair_excluded": 5, "translated_main_fair_rows_used": 0, "price_source": "real-vig multi-book sportsbook consensus (over_decimal/under_decimal include vig; market_p is proportional de-vig fair)", "rows_by_season_stat_band": {"2023-24|points": {"n": 2184, "35_65": 1404}, "2023-24|sog": {"n": 1644, "35_65": 1520}, "2024-25|points": {"n": 1416, "35_65": 123`.
- **Historical pair counts:** {"points": {"pairs": 14277, "pairs_PP1": 11862, "pairs_PP1_F": 7515, "games": 289, "dates": 287, "by_season_PP1": {"2023-24": 4341, "2024-25": 3538, "2025-26": 3983}}, "sog": {"pairs": 3134, "pairs_PP1": 2872, "pairs_PP1_F": 1911, "games": 289, "dates": 287, "by_season_PP1": {"2023-24": 1370, "2024-25": 900, "2025-26": 602}}}
- **F3 global Dec-2026 coverage (quote_time_log + results.jsonl):** `{"quote_time_log_dec_rows_joined": 1350889, "quote_time_log_dec_ticker_sides": 61885, "quote_time_log_dec_et_dates": 20, "quote_time_log_dec_min": "2026-12-03", "quote_time_log_dec_max": "2026-12-25", "series_joined_counts": {"KXNHLPTS": {"rows": 65236, "tickers": 2123}}}`; results audit `{"results_dec_rows": 31153, "results_dec_tickers": 31153, "results_dec_et_dates": 24, "results_dec_et_min": "2026-12-02", "results_dec_et_max": "2026-12-26"}`.
- **F3 KXNHLPTS legs:** `{"entry_rows_side": 4241, "paired_tickers_after_both_sides": 2120, "box_matched_tickers": 2060, "dnp_or_unmatched_excluded": 60, "box_outcome_agreement": 0.999515, "legs_after_ask_spread": 2060, "legs_dates": 14}`; lines={"1.5": 1510, "0.5": 318, "2.5": 232}.
- **F3 line-0.5 pair counts:** {"ALL_PAIRS": {"n": 326, "dates": 13}, "PP1": {"n": 41, "dates": 9}, "PP1_F": {"n": 16}}; coverage gates `{"global_15d_23k_gate": true, "kxnhlpts_cell_dates": 14, "kxnhlpts_cell_15d_gate": false, "f3_pp1_pair_dates": 9, "f3_cell_coverage_gate": false}`.
- **Local PBP cache audit:** `{"pbp_files": 4395, "seasons": {"2023-24": 1312, "2024-25": 1312, "2025-26": 1312, "2026-27": 459}, "date_min_et": "2023-10-10", "date_max_et": "2026-12-03", "team_game_rows": 8790, "target_team_games": 9070, "pbp_prior_coverage_before_fill": 0.9965, "total_penalties": 31989, "total_shots_on_goal": 222019, "total_goals": 26292, "et_vs_gameDate_mismatch": 0}`.
- **Read-only SQLite audit (`data/odds_hist.db?mode=ro`):** `{"path": "data/odds_hist.db", "opened_mode": "ro", "writes": 0, "available": true, "nhl_prop_rows": 64828, "nhl_books": 12, "nhl_min_commence_utc": "2023-10-10T21:38:00Z", "nhl_max_commence_utc": "2026-10-21T01:10:00Z", "nhl_markets": {"player_shots_on_goal": 41796, "player_points": 23032}}`.
- **Real combos audit (`data/real_kalshi_combos.jsonl`):** `{"path": "data/real_kalshi_combos.jsonl", "rows": 1905, "kxnhlp_market_ticker_rows": 0, "legs_files_scanned": 93, "legs_files_with_kxnhlpts": 33, "same_team_kxnhlpts_line05_pair_legs_files": 0}`.

## 3. Marginal NB2 fits
| Fold | Stat | n_train | alpha | nll | mean P(Y>=k) | empirical hit |
|---|---|---:|---:|---:|---:|---:|
| F1 | points | 47221 | 0.079 | 0.8644 | 0.3543 | 0.3453 |
| F1 | sog | 47221 | 0.092 | 1.6235 | 0.2439 | 0.2496 |
| F2 | points | 60000 | 0.062 | 0.8548 | 0.3507 | 0.3415 |
| F2 | sog | 60000 | 0.096 | 1.6018 | 0.2302 | 0.2351 |
| F3 | points | 60000 | 0.037 | 0.8628 | 0.3577 | 0.3483 |

## 4. Historical OOS calibration (F1/F2) vs B1_market_close and NB2 independence
Negative dBrier / dLogLoss means model beats baseline; CIs are gid- and ET-date-clustered B=2000. PP1 primary slice.
| Fold | Stat | Arm | n | hit | Brier Mkt | Brier Indep | dBrier vs Mkt | CI(gid) | dLL vs Mkt | CI(gid) | dBrier vs Indep | CI(gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|---|
| F1 | points | M_INDEP_NB2 | 3538 | 0.297 | 0.2083 | 0.2166 | 0.00828 | [0.00373, 0.01291] | 0.02366 | [0.01117, 0.03640] | 0.00000 | [0.00000, 0.00000] |
| F1 | points | M_GUMBEL_CONST | 3538 | 0.297 | 0.2083 | 0.2166 | -0.00046 | [-0.00324, 0.00215] | -0.00201 | [-0.00950, 0.00534] | -0.00874 | [-0.01377, -0.00376] |
| F1 | points | M_GUMBEL_BASE | 3538 | 0.297 | 0.2083 | 0.2166 | -0.00152 | [-0.00575, 0.00267] | -0.00462 | [-0.01568, 0.00648] | -0.00980 | [-0.01784, -0.00237] |
| F1 | points | M_GUMBEL_CRE1 | 3538 | 0.297 | 0.2083 | 0.2166 | -0.00153 | [-0.00574, 0.00265] | -0.00464 | [-0.01559, 0.00637] | -0.00981 | [-0.01780, -0.00240] |
| F1 | points | M_GUMBEL_CRE2 | 3538 | 0.297 | 0.2083 | 0.2166 | -0.00152 | [-0.00573, 0.00265] | -0.00463 | [-0.01561, 0.00643] | -0.00980 | [-0.01782, -0.00239] |
| F1 | points | M_GUMBEL_CRE3 | 3538 | 0.297 | 0.2083 | 0.2166 | -0.00150 | [-0.00570, 0.00266] | -0.00457 | [-0.01550, 0.00646] | -0.00978 | [-0.01777, -0.00236] |
| F1 | points | M_GUMBEL_CRE_ALL | 3538 | 0.297 | 0.2083 | 0.2166 | -0.00150 | [-0.00569, 0.00265] | -0.00457 | [-0.01562, 0.00656] | -0.00978 | [-0.01726, -0.00272] |
| F1 | points | M_MKT_GUMBEL | 3538 | 0.297 | 0.2083 | 0.2166 | -0.00267 | [-0.00755, 0.00237] | -0.00740 | [-0.01964, 0.00517] | -0.01095 | [-0.02018, -0.00189] |
| F1 | sog | M_INDEP_NB2 | 900 | 0.219 | 0.1700 | 0.1772 | 0.00713 | [0.00024, 0.01472] | 0.02748 | [0.00386, 0.05251] | 0.00000 | [0.00000, 0.00000] |
| F1 | sog | M_GUMBEL_CONST | 900 | 0.219 | 0.1700 | 0.1772 | 0.00410 | [0.00053, 0.00785] | 0.01177 | [0.00114, 0.02330] | -0.00303 | [-0.01045, 0.00343] |
| F1 | sog | M_GUMBEL_BASE | 900 | 0.219 | 0.1700 | 0.1772 | 0.00548 | [0.00092, 0.01006] | 0.01456 | [0.00147, 0.02746] | -0.00165 | [-0.01203, 0.00718] |
| F1 | sog | M_GUMBEL_CRE1 | 900 | 0.219 | 0.1700 | 0.1772 | 0.00543 | [0.00089, 0.01000] | 0.01442 | [0.00137, 0.02733] | -0.00171 | [-0.01196, 0.00705] |
| F1 | sog | M_GUMBEL_CRE2 | 900 | 0.219 | 0.1700 | 0.1772 | 0.00544 | [0.00091, 0.01000] | 0.01446 | [0.00149, 0.02737] | -0.00169 | [-0.01204, 0.00709] |
| F1 | sog | M_GUMBEL_CRE3 | 900 | 0.219 | 0.1700 | 0.1772 | 0.00546 | [0.00094, 0.01004] | 0.01450 | [0.00153, 0.02739] | -0.00167 | [-0.01202, 0.00710] |
| F1 | sog | M_GUMBEL_CRE_ALL | 900 | 0.219 | 0.1700 | 0.1772 | 0.00527 | [0.00044, 0.00985] | 0.01404 | [0.00023, 0.02692] | -0.00186 | [-0.01181, 0.00688] |
| F1 | sog | M_MKT_GUMBEL | 900 | 0.219 | 0.1700 | 0.1772 | 0.00384 | [-0.00150, 0.00866] | 0.00970 | [-0.00477, 0.02317] | -0.00329 | [-0.01650, 0.00838] |
| F2 | points | M_INDEP_NB2 | 3983 | 0.223 | 0.1715 | 0.1722 | 0.00067 | [-0.00247, 0.00381] | 0.00227 | [-0.00651, 0.01107] | 0.00000 | [0.00000, 0.00000] |
| F2 | points | M_GUMBEL_CONST | 3983 | 0.223 | 0.1715 | 0.1722 | 0.00314 | [-0.00037, 0.00613] | 0.00865 | [-0.00146, 0.01721] | 0.00247 | [-0.00290, 0.00776] |
| F2 | points | M_GUMBEL_BASE | 3983 | 0.223 | 0.1715 | 0.1722 | 0.00529 | [0.00105, 0.00926] | 0.01396 | [0.00192, 0.02494] | 0.00462 | [-0.00204, 0.01092] |
| F2 | points | M_GUMBEL_CRE1 | 3983 | 0.223 | 0.1715 | 0.1722 | 0.00527 | [0.00102, 0.00924] | 0.01389 | [0.00189, 0.02485] | 0.00460 | [-0.00207, 0.01089] |
| F2 | points | M_GUMBEL_CRE2 | 3983 | 0.223 | 0.1715 | 0.1722 | 0.00527 | [0.00103, 0.00924] | 0.01391 | [0.00187, 0.02489] | 0.00461 | [-0.00205, 0.01089] |
| F2 | points | M_GUMBEL_CRE3 | 3983 | 0.223 | 0.1715 | 0.1722 | 0.00530 | [0.00105, 0.00927] | 0.01399 | [0.00195, 0.02506] | 0.00464 | [-0.00204, 0.01093] |
| F2 | points | M_GUMBEL_CRE_ALL | 3983 | 0.223 | 0.1715 | 0.1722 | 0.00527 | [0.00077, 0.00925] | 0.01389 | [0.00118, 0.02506] | 0.00460 | [-0.00205, 0.01068] |
| F2 | points | M_MKT_GUMBEL | 3983 | 0.223 | 0.1715 | 0.1722 | 0.00702 | [0.00227, 0.01131] | 0.01721 | [0.00456, 0.02874] | 0.00635 | [-0.00122, 0.01342] |
| F2 | sog | M_INDEP_NB2 | 602 | 0.168 | 0.1403 | 0.1400 | -0.00030 | [-0.00558, 0.00562] | 0.00020 | [-0.01727, 0.02013] | 0.00000 | [0.00000, 0.00000] |
| F2 | sog | M_GUMBEL_CONST | 602 | 0.168 | 0.1403 | 0.1400 | 0.00586 | [0.00226, 0.00972] | 0.01671 | [0.00682, 0.02745] | 0.00616 | [-0.00015, 0.01246] |
| F2 | sog | M_GUMBEL_BASE | 602 | 0.168 | 0.1403 | 0.1400 | 0.00874 | [0.00451, 0.01306] | 0.02432 | [0.01273, 0.03611] | 0.00904 | [0.00079, 0.01635] |
| F2 | sog | M_GUMBEL_CRE1 | 602 | 0.168 | 0.1403 | 0.1400 | 0.00839 | [0.00422, 0.01264] | 0.02352 | [0.01178, 0.03507] | 0.00869 | [0.00046, 0.01597] |
| F2 | sog | M_GUMBEL_CRE2 | 602 | 0.168 | 0.1403 | 0.1400 | 0.00867 | [0.00447, 0.01295] | 0.02416 | [0.01256, 0.03585] | 0.00897 | [0.00074, 0.01625] |
| F2 | sog | M_GUMBEL_CRE3 | 602 | 0.168 | 0.1403 | 0.1400 | 0.00865 | [0.00444, 0.01293] | 0.02410 | [0.01252, 0.03580] | 0.00895 | [0.00072, 0.01624] |
| F2 | sog | M_GUMBEL_CRE_ALL | 602 | 0.168 | 0.1403 | 0.1400 | 0.00823 | [0.00388, 0.01237] | 0.02313 | [0.01120, 0.03441] | 0.00853 | [0.00016, 0.01575] |
| F2 | sog | M_MKT_GUMBEL | 602 | 0.168 | 0.1403 | 0.1400 | 0.00192 | [0.00069, 0.00307] | 0.00571 | [0.00210, 0.00905] | 0.00222 | [-0.00517, 0.00890] |

## 5. Creative variable expansion (PBP-derived, walk-forward)
- Three PBP-cache creative interactions tested as `M_GUMBEL_CRE1/2/3` and combined `M_GUMBEL_CRE_ALL`; all included in global BH/Holm formal-test family. See JSON `formal_tests` and historical tables above.

## 6. F3 Dec-2026 real Kalshi KXNHLPTS pair results (zero-refit)
- F3 SOG>=3: **structurally unavailable** (KXNHLSOG has zero quote/results in Dec-2026 store).
- Pricing arms: `REAL_LEGASK_PRODUCT` = product of real KXNHLPTS YES asks + exact ceil 0.07 taker fee on the combo ask; `FAIRCORR_MARKUP_DIAG` = model-correlation markup diagnostic only.
| Slice | Arm | n | dates | hit | mean ask | ROI prod | CI(gid) | CI(date) | p_le0(gid) |
|---|---|---:|---:|---:|---:|---:|---|---|---:|
| PP1 | M_INDEP_NB2 | 41 | 9 | 0.293 | 0.272 | 0.0207 | [-0.4227, 0.5204] | [-0.4470, 0.5967] | 0.505 |
| PP1 | M_GUMBEL_CONST | 41 | 9 | 0.293 | 0.272 | 0.0207 | [-0.4356, 0.4900] | [-0.4709, 0.6275] | 0.470 |
| PP1 | M_GUMBEL_BASE | 41 | 9 | 0.293 | 0.272 | 0.0207 | [-0.4346, 0.5012] | [-0.4651, 0.6043] | 0.510 |
| PP1 | M_GUMBEL_CRE1 | 41 | 9 | 0.293 | 0.272 | 0.0207 | [-0.4346, 0.5012] | [-0.4651, 0.6043] | 0.510 |
| PP1 | M_GUMBEL_CRE2 | 41 | 9 | 0.293 | 0.272 | 0.0207 | [-0.4346, 0.5012] | [-0.4651, 0.6043] | 0.510 |
| PP1 | M_GUMBEL_CRE3 | 41 | 9 | 0.293 | 0.272 | 0.0207 | [-0.4346, 0.5012] | [-0.4651, 0.6043] | 0.510 |
| PP1 | M_GUMBEL_CRE_ALL | 41 | 9 | 0.293 | 0.272 | 0.0207 | [-0.4435, 0.5280] | [-0.4749, 0.6240] | 0.484 |
| PP1 | M_MKT_GUMBEL | 41 | 9 | 0.293 | 0.272 | 0.0207 | [-0.4372, 0.5131] | [-0.4721, 0.5848] | 0.498 |
| PP1_F | M_INDEP_NB2 | 16 | 7 | 0.500 | 0.400 | 0.2020 | [-0.2104, 0.5404] | [-0.1748, 0.5020] | 0.155 |
| PP1_F | M_GUMBEL_CONST | 16 | 7 | 0.500 | 0.400 | 0.2020 | [-0.2384, 0.5314] | [-0.1750, 0.4858] | 0.164 |
| PP1_F | M_GUMBEL_BASE | 16 | 7 | 0.500 | 0.400 | 0.2020 | [-0.2310, 0.5457] | [-0.1790, 0.5090] | 0.156 |
| PP1_F | M_GUMBEL_CRE1 | 16 | 7 | 0.500 | 0.400 | 0.2020 | [-0.2310, 0.5457] | [-0.1790, 0.5090] | 0.156 |
| PP1_F | M_GUMBEL_CRE2 | 16 | 7 | 0.500 | 0.400 | 0.2020 | [-0.2310, 0.5457] | [-0.1790, 0.5090] | 0.156 |
| PP1_F | M_GUMBEL_CRE3 | 16 | 7 | 0.500 | 0.400 | 0.2020 | [-0.2310, 0.5457] | [-0.1790, 0.5090] | 0.156 |
| PP1_F | M_GUMBEL_CRE_ALL | 16 | 7 | 0.500 | 0.400 | 0.2020 | [-0.2282, 0.5354] | [-0.1739, 0.4960] | 0.164 |
| PP1_F | M_MKT_GUMBEL | 16 | 7 | 0.500 | 0.400 | 0.2020 | [-0.2381, 0.5202] | [-0.1748, 0.4836] | 0.148 |
| ALL_PAIRS | M_INDEP_NB2 | 326 | 13 | 0.181 | 0.150 | 0.1133 | [-0.3371, 0.5631] | [-0.4829, 0.7137] | 0.329 |
| ALL_PAIRS | M_GUMBEL_CONST | 326 | 13 | 0.181 | 0.150 | 0.1133 | [-0.3143, 0.5698] | [-0.4725, 0.6707] | 0.320 |
| ALL_PAIRS | M_GUMBEL_BASE | 326 | 13 | 0.181 | 0.150 | 0.1133 | [-0.3218, 0.5532] | [-0.4797, 0.6576] | 0.335 |
| ALL_PAIRS | M_GUMBEL_CRE1 | 326 | 13 | 0.181 | 0.150 | 0.1133 | [-0.3218, 0.5532] | [-0.4797, 0.6576] | 0.335 |
| ALL_PAIRS | M_GUMBEL_CRE2 | 326 | 13 | 0.181 | 0.150 | 0.1133 | [-0.3218, 0.5532] | [-0.4797, 0.6576] | 0.335 |
| ALL_PAIRS | M_GUMBEL_CRE3 | 326 | 13 | 0.181 | 0.150 | 0.1133 | [-0.3218, 0.5532] | [-0.4797, 0.6576] | 0.335 |
| ALL_PAIRS | M_GUMBEL_CRE_ALL | 326 | 13 | 0.181 | 0.150 | 0.1133 | [-0.3079, 0.5667] | [-0.4733, 0.6782] | 0.314 |
| ALL_PAIRS | M_MKT_GUMBEL | 326 | 13 | 0.181 | 0.150 | 0.1133 | [-0.3357, 0.5632] | [-0.4650, 0.6681] | 0.327 |

**Model-selected (`POS_EDGE`, p_model > combo_cost) real-leg-ask-product ROI, primary arm & slices:**
| Slice | Arm | n | dates | mean ask | ROI post-fee | CI(gid) | CI(date) | p_le0(gid) |
|---|---|---:|---:|---:|---:|---|---|---:|
| PP1 | M_GUMBEL_BASE | 26 | 9 | 0.148 | -0.2825 | [-1.0000, 0.3668] | [-1.0000, 0.4468] | 0.846 |
| PP1_F | M_GUMBEL_BASE | 7 | 4 | 0.149 | -0.1081 | [-1.0000, 0.7255] | [-1.0000, 0.7392] | 0.745 |
| ALL_PAIRS | M_GUMBEL_BASE | 258 | 13 | 0.113 | 0.0645 | [-0.3648, 0.4907] | [-0.5074, 0.5947] | 0.420 |

## 7. Multiplicity, gates, counterargument, verdict
- Formal tests=255; global BH q<=0.05 gid=27, date=26; Holm gid=0; by-family `{"FBQ708_HIST_DBRIER_VS_MKT": {"n": 56, "q_bh_gid_le05": 0, "q_bh_date_le05": 0, "holm_gid_le05": 0}, "FBQ708_HIST_DLOGLOSS_VS_MKT": {"n": 56, "q_bh_gid_le05": 0, "q_bh_date_le05": 0, "holm_gid_le05": 0}, "FBQ708_HIST_DBRIER_VS_INDEP": {"n": 56, "q_bh_gid_le05": 13, "q_bh_date_le05": 12, "holm_gid_le05": 0}, "FBQ708_HIST_DLOGLOSS_VS_INDEP": {"n": 56, "q_bh_gid_le05": 14, "q_bh_date_le05": 14, "holm_gid_le05": 0}, "FBQ708_F3_DBRIER_VS_MID": {"n": 8, "q_bh_gid_le05": 0, "q_bh_date_le05": 0, "holm_gid_le05": 0}, "FBQ708_F3_DLL_VS_MID": {"n": 8, "q_bh_gid_le05": 0, "q_bh_date_le05": 0, "holm_gid_le05": 0}, "FBQ708_F3_ROI": {"n": 15, "q_bh_gid_le05": 0, "q_bh_date_le05": 0, "holm_gid_le05": 0}}`.
- Historical log-loss pass cells=0; Brier pass=0; F3 Kalshi-mid pass=0; F3 ROI 15+date pass=0.
- EDGE requires joint log-loss beating BOTH independence and B1/Kalshi-mid (BH q<=0.05, gid+date clustered CI) AND positive F3 post-fee real-ask ROI (clustered CI>0, BH q<=0.05) with F3 cell coverage >=15 ET dates. F3 global coverage=20 dates/61885 ticker-sides (global gate=True); KXNHLPTS cell=14 dates (<15); F3 PP1 pair cell=9 dates (<15); F3 ALL pair cell=13 dates (<15); KXNHLSOG has zero Dec-2026 quotes/results; fail-closed NO EDGE.
- **Strongest counterargument tested head-on:** the apparent co-scoring lift is mechanical shared ice/team-scoring dependence already embedded in market marginals. Head-to-head test = `M_MKT_GUMBEL` (market marginals + Gumbel dependence) and NB2 independence vs B1_market_close; plus the fact that F3 KXNHLPTS/PP1 pair dates are below the 15-date gate and KXNHLSOG is absent.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 8. Maker adverse-selection simulation (diagnostic only)
- Source: `fbq404_work/shadow_sim.parquet`, raw shadow_quotes.db used=False, rows=282, tickers=282, gids=33, ET dates=6 (<15 => `maker_claim_allowed=False`), f3 line-0.5 leg overlap=66.
- ALL bid: n=282, n_fill=59, fill_rate=0.2092, y_all=0.2305, y_fill=0.1017, adverse_vs_all=-0.1288, maker_roi_fill=-0.5448, CI_gid=[-0.8292, -0.1459], CI_date=[-0.7812, -0.2870].
- ALL bid1c: n=282, n_fill=105, fill_rate=0.3723, y_all=0.2305, y_fill=0.1714, adverse_vs_all=-0.0591, maker_roi_fill=-0.2376, CI_gid=[-0.5928, 0.1120], CI_date=[-0.6750, -0.1255].
- 35_65 bid: n=33, n_fill=4, fill_rate=0.1212, y_all=0.4545, y_fill=0.0000, adverse_vs_all=-0.4545, maker_roi_fill=-1.0000, CI_gid=[-1.0000, -1.0000], CI_date=[-1.0000, -1.0000].
- 35_65 bid1c: n=33, n_fill=11, fill_rate=0.3333, y_all=0.4545, y_fill=0.2727, adverse_vs_all=-0.1818, maker_roi_fill=-0.3007, CI_gid=[-1.0000, 0.5218], CI_date=[-0.6854, 0.3453].

## 9. Frozen evaluator / blind recompute
- Primary F3 rows=41, variant=FBQ708_PRIMARY_F3_KXNHLPTS_PP1, band=ALL, n_dates=9, frozen metrics: `{"n": 41, "n_priced": 41, "hit_rate": 0.292683, "roi_pre_fee": -0.078813, "roi_post_fee": -0.128349, "p_value_roi_post_fee_le0": 0.694153, "brier_model": 0.167498, "brier_market": 0.143935, "brier_skill_vs_market": -0.16371, "log_loss": 0.514565}`; blind_recompute result=REPRO_OK_NO_EDGE.
- Per-row predictions CSV `research/freebuff_runs/fbq708_fbq675_c1_nhl_pp1_linemate_penalty_score_state_bivariate_stacks_preds.csv` generated for frozen evaluation; deleted after evaluator because verdict is not a certified EDGE winner: `True`.

## 10. Guardrails & artifacts
- Read-only derived parquet/pkl/json + read-only SQLite audit only (`?mode=ro`); zero writes to DBs; zero `translated_main_fair`/synthetic-ask rows; real-vig `market_p` (F1/F2) + real Kalshi YES asks (F3); ET `slate_date` joins; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; B=2000 gid/date clustered bootstrap; BH+Holm multiplicity; zero live wiring/bets/APIs/secrets/git commit/push.
- Artifacts: script `fbq708_fbq675_c1_nhl_pp1_linemate_penalty_score_state_bivariate_stacks.py`, JSON `fbq708_fbq675_c1_nhl_pp1_linemate_penalty_score_state_bivariate_stacks.json`, report `fbq708_fbq675_c1_nhl_pp1_linemate_penalty_score_state_bivariate_stacks.md`, 5-line summary appended to `MASTER_FINDINGS.md`; non-winner prediction dump deleted per disk hygiene.
