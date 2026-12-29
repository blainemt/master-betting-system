# FBQ-693: NFL Receiving Yards Hidden Locks: Causal WOPR x Pass-Funnel Defense (Top-10 Run-D, Bottom-10 Pass-D)

Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | seed=6932026 | B=2000 gid/ET-date clustered bootstrap | runtime=60.6s

## 1. Hypothesis & design
- Hypothesis: pass-funnel defenses (top-10 run-D, bottom-10 pass-D) force higher pass rates; combine strictly causal WOPR (target share + air-yards share) with opponent run-vs-pass EPA funnel. Receiving yards = exact discrete compound sum `Yards = sum_{i=1}^{N_catch} Y_i`: Hurdle-NB targets count conditioned on causal WOPR, opponent funnel flag/score, WOPR x funnel and script/snap-share x strictly-prior-season PBP per-catch yards role distribution, convolved by exact FFT.
- Fixed chronological WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap; Nov 28-29 excluded; full multi-season 2020-2025 nflverse expanding WF audit (train 2020..t-1 -> test t, t=2021..2025).
- Per-touch distributions fitted strictly on prior-season PBP events (F1: PBP 2023; F2: PBP 2023-2024), with PBP 2023 structural fallback for early non-market audit seasons (2021-2023).
- Benchmarks: real-vig `book_contract` closing fair (`B1_market_close`, fair != ask; `translated_main_fair` banned, used=0) for marginal yard cells; independent fair product for same-player pair cells; Gaussian/t4/t8 copula baselines; 2020-2025 audit uses train empirical tail product.
- Models: `HNB_MIXGAMMA_FFT` (uncond count + global mixture-Gamma), `HNB_MIXGAMMA_FFT_COND` (cond count + role mixture-Gamma), `HNB_GAMMA1_FFT` (single-Gamma ablation), `HNB_EMPIRICAL_FFT` (empirical PBP ablation), `HNB_PLATT`, `HNB_RESID_CORE/STRUCT/CREATIVE` (L2 logistic residual over market logit); pair cells add `HNB_MIXGAMMA_MKTCAL`, `HNB_MIXGAMMA_RAW`, `HNB_GAMMA1_MKTCAL` and copulas.
- t2735u creative candidates: spread/script snap-share features (lead/trail carry/target share, blowout proxy, vacated volume, role-flip, deep/contested targets, aDOT, weather interactions) tested univariately walk-forward.

## 2. Data & guardrail audit
| Audit | Value |
|---|---|
| NFL master rows 2020-2025 | 107,252 |
| NFL real-vig book_contract legs | 32,598 |
| NFL translated_main_fair rows banned (unused) | 0 |
| fair==ask rate after filter | 0.000000 |
| PBP catch events (fitted seasons) | 43,975 |
| PBP rush events (fitted seasons) | 56,053 |
| PBP catch 20+ yd chunk share | 0.1386 |
| PBP rush 20+ yd chunk share | 0.0231 |
| F3 quote_time_log legs / ET dates | 66,491 / 24 |
| F3 NFL player-prop quote rows | 0 |
| F3 results.jsonl NFL rows | 0 |
| Derived kalshi_2026 props rows / ET dates / settled | 3,725 / 5 / 0 |
| F3 global 15+ ET-date gate | True |
| F3 NFL-prop 15+ ET-date gate | False |
| Causal WOPR vs legacy corr | 0.9905382166646489 |
| Causal WOPR nonnull rate | 1.0 |
| Pass-funnel flag rate (player-weeks) | 0.09670682131801737 |
| Pass-funnel defenses per week (mean) | 2.8536585365853657 |

## 3. Hurdle-NB x mixture-Gamma fit audit
- F1: train seasons=[2023], test season=2024, pbp=[2023]; rush mix w_chunk=0.0229 mean_y=4.191 (emp 4.195); rec mix w_chunk=0.1270 mean_y=10.591 (emp 10.885).
- F2: train seasons=[2023, 2024], test season=2025, pbp=[2023, 2024]; rush mix w_chunk=0.0237 mean_y=4.311 (emp 4.316); rec mix w_chunk=0.1242 mean_y=10.594 (emp 10.896).
- FFT certificate: n_checked=30 max_abs_diff_vs_direct=6.938893903907228e-18.
- Mixture-Gamma discretization audit (F2): `{"rush": {"n_events": 29293, "empirical_mean": 4.316082340490902, "model_mean": 4.310945224744472, "tail_by_threshold": {"20": {"empirical": 0.023862356194312633, "model": 0.02394675046762241, "abs_diff": 8.439427330977564e-05}, "40": {"empirical": 0.004335506776362953, "model": 0.004016869836298343, "abs_diff": 0.0003186369400646101}, "60": {"empirical": 0.0011606868535144915, "model": 0.0009102290276471472, "abs_diff": 0.0002504578258673443}}}, "rec": {"n_events": 23437, "empirical_mean": 10.89640312326663, "model_mean": 10.5936058187393, "tail_by_threshold": {"20": {"empirical": 0.1377309382600162, "model": 0.14051069582791265, "abs_diff": 0.002779757567896446}, "40": {"empirical": 0.02163246149251184, "model": 0.01943465012414436, "abs_diff": 0.00219781136836748}, "60": {"empirical": 0.004693433459913811, "model": 0.003667127929708025, "abs_diff": 0.0010263055302057863}}}}`

## 4. Formal multiplicity & gates
- Formal tests=292, with p=292, BH q<=0.05=46, Holm q<=0.05=0, family BH=46.
- Hist F1 pass=True, F2 pass=True, matched F1&F2 specs=['same_rec_yds_oo|COP_GAUSS', 'same_rec_yds_oo|COP_T4', 'same_rec_yds_oo|COP_T8', 'same_rec_yds_oo|HNB_GAMMA1_MKTCAL', 'same_rec_yds_oo|HNB_MIXGAMMA_MKTCAL', 'same_rec_yds_uu|COP_GAUSS', 'same_rec_yds_uu|COP_T4', 'same_rec_yds_uu|COP_T8', 'same_rec_yds_uu|HNB_GAMMA1_MKTCAL', 'same_rec_yds_uu|HNB_MIXGAMMA_MKTCAL', 'same_rush_att_yds_oo|HNB_GAMMA1_MKTCAL', 'same_rush_att_yds_oo|HNB_MIXGAMMA_MKTCAL']; 2020-2025 multiseason audit passes=20.
- F3 Kalshi-mid score pass=False (0 cells); F3 real-ask taker ROI pass=False (0 arms); maker shadow dates=10 (<15 diagnostic), maker AS pass=False.

## 5. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)
### Marginal yard cells
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| HIST|rush_yds_oo|F1|HNB_RESID_CORE|vs_B1 | 1097 | 0.0007 | 0.0010 | [-0.0038, 0.0052] | [-0.0034, 0.0050] | 1.0000 |
| HIST|rush_yds_uu|F1|HNB_RESID_CORE|vs_B1 | 1097 | 0.0007 | 0.0010 | [-0.0038, 0.0051] | [-0.0037, 0.0049] | 1.0000 |
| HIST|rush_yds_uu|F1|HNB_RESID_STRUCT|vs_B1 | 1097 | 0.0031 | 0.0062 | [-0.0026, 0.0086] | [-0.0015, 0.0081] | 1.0000 |
| HIST|rec_yds_uu|F1|HNB_PLATT|vs_B1 | 2278 | 0.0009 | 0.0018 | [-0.0005, 0.0021] | [-0.0005, 0.0022] | 1.0000 |
| HIST|rush_yds_oo|F1|HNB_RESID_STRUCT|vs_B1 | 1097 | 0.0031 | 0.0062 | [-0.0023, 0.0085] | [-0.0016, 0.0081] | 1.0000 |
| HIST|rec_yds_oo|F1|HNB_PLATT|vs_B1 | 2278 | 0.0009 | 0.0018 | [-0.0003, 0.0021] | [-0.0005, 0.0021] | 1.0000 |
| HIST|rec_yds_uu|F1|HNB_RESID_WOPR_FUNNEL|vs_B1 | 2278 | 0.0014 | 0.0028 | [-0.0004, 0.0032] | [-0.0005, 0.0031] | 1.0000 |
| HIST|rec_yds_oo|F1|HNB_RESID_WOPR|vs_B1 | 2278 | 0.0013 | 0.0027 | [-0.0006, 0.0030] | [-0.0004, 0.0030] | 1.0000 |
| HIST|rec_yds_uu|F2|HNB_RESID_WOPR|vs_B1 | 2437 | -0.0009 | -0.0019 | [-0.0023, 0.0005] | [-0.0025, 0.0005] | 0.6871 |
| HIST|rec_yds_oo|F2|HNB_RESID_WOPR|vs_B1 | 2437 | -0.0009 | -0.0019 | [-0.0024, 0.0006] | [-0.0025, 0.0005] | 0.7067 |
| HIST|rec_yds_uu|F2|HNB_RESID_STRUCT|vs_B1 | 2437 | -0.0013 | -0.0027 | [-0.0036, 0.0011] | [-0.0036, 0.0011] | 0.7886 |
| HIST|rec_yds_oo|F2|HNB_RESID_STRUCT|vs_B1 | 2437 | -0.0013 | -0.0027 | [-0.0036, 0.0012] | [-0.0035, 0.0012] | 0.8040 |
| HIST|rec_yds_uu|F2|HNB_RESID_CORE|vs_B1 | 2437 | -0.0005 | -0.0010 | [-0.0019, 0.0009] | [-0.0019, 0.0010] | 0.8991 |
| HIST|rec_yds_oo|F2|HNB_RESID_CORE|vs_B1 | 2437 | -0.0005 | -0.0010 | [-0.0019, 0.0009] | [-0.0020, 0.0009] | 0.8991 |
| HIST|rec_yds_uu|F2|HNB_RESID_FUNNEL|vs_B1 | 2437 | -0.0003 | -0.0007 | [-0.0017, 0.0008] | [-0.0015, 0.0010] | 0.8991 |
| HIST|rec_yds_oo|F2|HNB_RESID_FUNNEL|vs_B1 | 2437 | -0.0003 | -0.0007 | [-0.0017, 0.0010] | [-0.0015, 0.0009] | 0.8991 |
### Same-player pair cells
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| HIST|same_rec_yds_uu|F1|HNB_MIXGAMMA_MKTCAL|vs_B1 | 2116 | -0.0230 | -0.0555 | [-0.0293, -0.0167] | [-0.0302, -0.0162] | 0.0033 |
| HIST|same_rec_yds_uu|F1|COP_GAUSS|vs_B1 | 2116 | -0.0229 | -0.0552 | [-0.0282, -0.0176] | [-0.0291, -0.0169] | 0.0033 |
| HIST|same_rec_yds_uu|F1|COP_T8|vs_B1 | 2116 | -0.0228 | -0.0552 | [-0.0280, -0.0176] | [-0.0291, -0.0171] | 0.0033 |
| HIST|same_rec_yds_uu|F1|COP_T4|vs_B1 | 2116 | -0.0228 | -0.0551 | [-0.0282, -0.0174] | [-0.0290, -0.0170] | 0.0033 |
| HIST|same_rec_yds_uu|F1|HNB_GAMMA1_MKTCAL|vs_B1 | 2116 | -0.0226 | -0.0546 | [-0.0286, -0.0166] | [-0.0291, -0.0162] | 0.0033 |
| HIST|same_rec_yds_oo|F1|HNB_GAMMA1_MKTCAL|vs_B1 | 2116 | -0.0188 | -0.0450 | [-0.0246, -0.0130] | [-0.0267, -0.0106] | 0.0033 |
| HIST|same_rush_att_yds_oo|F1|HNB_GAMMA1_MKTCAL|vs_B1 | 1097 | -0.0187 | -0.0522 | [-0.0251, -0.0125] | [-0.0247, -0.0128] | 0.0033 |
| HIST|same_rec_yds_oo|F1|COP_T4|vs_B1 | 2116 | -0.0185 | -0.0455 | [-0.0253, -0.0120] | [-0.0260, -0.0103] | 0.0033 |
| HIST|same_rec_yds_uu|F2|COP_GAUSS|vs_B1 | 2355 | -0.0303 | -0.0717 | [-0.0363, -0.0245] | [-0.0357, -0.0240] | 0.0033 |
| HIST|same_rec_yds_uu|F2|COP_T8|vs_B1 | 2355 | -0.0303 | -0.0717 | [-0.0363, -0.0242] | [-0.0361, -0.0235] | 0.0033 |
| HIST|same_rec_yds_uu|F2|COP_T4|vs_B1 | 2355 | -0.0302 | -0.0717 | [-0.0362, -0.0243] | [-0.0363, -0.0235] | 0.0033 |
| HIST|same_rec_yds_uu|F2|HNB_MIXGAMMA_MKTCAL|vs_B1 | 2355 | -0.0292 | -0.0687 | [-0.0363, -0.0216] | [-0.0363, -0.0212] | 0.0033 |
| HIST|same_rec_yds_uu|F2|HNB_GAMMA1_MKTCAL|vs_B1 | 2355 | -0.0286 | -0.0674 | [-0.0357, -0.0216] | [-0.0350, -0.0213] | 0.0033 |
| HIST|same_rec_yds_oo|F2|HNB_GAMMA1_MKTCAL|vs_B1 | 2355 | -0.0188 | -0.0454 | [-0.0249, -0.0127] | [-0.0250, -0.0133] | 0.0033 |
| HIST|same_rec_yds_oo|F2|HNB_MIXGAMMA_MKTCAL|vs_B1 | 2355 | -0.0186 | -0.0450 | [-0.0251, -0.0122] | [-0.0256, -0.0129] | 0.0033 |
| HIST|same_rec_yds_oo|F2|COP_T4|vs_B1 | 2355 | -0.0177 | -0.0438 | [-0.0243, -0.0116] | [-0.0245, -0.0120] | 0.0033 |

## 6. 2020-2025 multi-season expanding WF non-market calibration audit
| test season | market | n | hit | mean base | mean uncond | mean cond | pbp_fallback |
|---|---|---|---|---|---|---|---|
| 2021 | rec | 4661 | 0.458 | 0.493 | 0.410 | 0.460 | True |
| 2021 | rush | 2326 | 0.457 | 0.479 | 0.378 | 0.449 | True |
| 2022 | rec | 4703 | 0.468 | 0.495 | 0.416 | 0.483 | True |
| 2022 | rush | 2398 | 0.457 | 0.472 | 0.383 | 0.461 | True |
| 2023 | rec | 4686 | 0.467 | 0.493 | 0.418 | 0.484 | True |
| 2023 | rush | 2371 | 0.474 | 0.472 | 0.397 | 0.474 | True |
| 2024 | rec | 4595 | 0.480 | 0.491 | 0.420 | 0.494 | False |
| 2024 | rush | 2359 | 0.480 | 0.475 | 0.398 | 0.472 | False |
| 2025 | rec | 4656 | 0.471 | 0.491 | 0.418 | 0.493 | False |
| 2025 | rush | 2383 | 0.472 | 0.470 | 0.392 | 0.468 | False |
- Baseline is the train empirical tail by position group (non-market proxy); audit is supplementary, not a market-odds gate.

## 7. t2735u creative candidate variables
| id | n | dBrier | dLL | q_BH |
|---|---|---|---|---|
| T2735U|rec_yds_oo|F2|wopr_causal_ewm5 | 2437 | -0.0009 | -0.0019 | 0.6871 |
| T2735U|rec_yds_uu|F2|wopr_causal_ewm5 | 2437 | -0.0009 | -0.0019 | 0.6946 |
| T2735U|rec_yds_uu|F2|clean_th_nfl_blowout_prob_proxy | 2437 | -0.0007 | -0.0014 | 0.8702 |
| T2735U|rec_yds_oo|F2|clean_th_nfl_blowout_prob_proxy | 2437 | -0.0007 | -0.0014 | 0.8703 |
| T2735U|rec_yds_uu|F2|clean_tb_nfl_p_yac_per_rec_prior | 2437 | -0.0007 | -0.0014 | 0.8991 |
| T2735U|rec_yds_uu|F2|slot_x_wind | 2437 | -0.0007 | -0.0013 | 0.8991 |
| T2735U|rec_yds_oo|F2|pass_d_rank_bad | 2437 | -0.0007 | -0.0013 | 0.8991 |
| T2735U|rec_yds_uu|F2|pass_d_rank_bad | 2437 | -0.0007 | -0.0013 | 0.8991 |
| T2735U|rec_yds_oo|F2|clean_tb_nfl_p_yac_per_rec_prior | 2437 | -0.0007 | -0.0014 | 0.8991 |
| T2735U|rec_yds_oo|F2|slot_x_wind | 2437 | -0.0007 | -0.0013 | 0.8991 |
| T2735U|rec_yds_uu|F2|allowed_pass_epa_att_ewm5 | 2437 | -0.0006 | -0.0012 | 0.8991 |
| T2735U|rec_yds_oo|F2|allowed_pass_epa_att_ewm5 | 2437 | -0.0006 | -0.0012 | 0.8991 |
| T2735U|rec_yds_uu|F2|run_d_rank_good | 2437 | -0.0005 | -0.0011 | 0.8991 |
| T2735U|rec_yds_oo|F2|clean_ta_nfl_p_tgt_share_trail7 | 2437 | -0.0006 | -0.0013 | 0.8991 |
| T2735U|rec_yds_uu|F2|clean_ta_nfl_p_tgt_share_trail7 | 2437 | -0.0006 | -0.0013 | 0.8991 |
| T2735U|rec_yds_uu|F2|clean_ta_nfl_p_tgt_share_neutral | 2437 | -0.0005 | -0.0010 | 0.8991 |

## 8. F3 Dec-2026 real-ask audit & derived pricing diagnostic
- Global quote_time_log: `{"rows": 3012304, "tickers": 66491, "et_dates": 24, "nov2829_rows": 0}`; NFL series: `[{"series": "KXNFLSPREAD", "rows": 68842, "tickers": 1002, "et_dates": 12}, {"series": "KXNFLTOTAL", "rows": 50844, "tickers": 741, "et_dates": 12}, {"series": "KXNFLGAME", "rows": 5352, "tickers": 78, "et_dates": 12}]`; NFL player-prop quote rows=0; results.jsonl: `{"rows": 31540, "nfl_rows": 0}`.
- Derived kalshi_2026 props audit: `{"rows": 3725, "markets": {"player_reception_yds": 1723, "player_receptions": 989, "player_rush_yds": 726, "player_pass_yds": 287}, "et_dates": 5, "date_min": "2026-12-24", "date_max": "2026-12-28", "games": 16, "valid_spread_rows": 2425, "valid_spread_dates": 5, "settled_actual_nonnull": 0, "settled_y_nonnull": 0}`; F3 NFL-prop 15+ ET-date gate=False.
- Derived Rec+RecYds modal pair pricing diagnostic (unsettled, no ROI claim): `{"available": true, "note": "Derived kalshi_2026 props are unsettled (0 settled outcomes) and span <15 ET dates; pricing diagnostic only, NOT a settled ROI/EDGE claim. Exact ceil taker fee applied conceptually; no synthetic-ask ROI claim.", "n": 145, "et_dates": 4, "games": 14, "mean_model_raw": 0.29447501045893154, "mean_model_mktcal": 0.37683348141104045, "mean_kalshi_mid_pair": 0.2413453448275862, "mean_prod_ask": 0.2536324137931034, "settled_rows": 0}`.
- No settled F3 real-ask NFL prop outcomes exist, so no taker/maker ROI or EDGE claim is made.

## 9. RFQ haircut audit & maker fill simulation diagnostic
- RFQ audit: `{"source": "data/real_kalshi_combos.jsonl (read-only)", "custom_rows": 1869, "custom_rows_with_legs": 811, "same_player_rec_recyds_pair_occurrences": 46, "same_player_rec_recyds_pairs_with_quoted_joint_ask": 0, "direct_2leg_same_player_rec_recyds_priced_quotes": 0, "same_player_rush_att_rush_yds_pair_occurrences": 0, "priced_multi_leg_cuts_n": 96, "empirical_priced_cut_median": 1.0, "per_leg_cut_median": 1.0, "note": "No direct 2-leg same-player NFL Rec+RecYds or RushAtt+RushYds RFQ quote exists; nth-root RFQ smearing banned; fair-correlation markup used for pair diagnostics only."}`.
- Maker fill simulation (CoS-064 Guardrail 3): `{"maker_roi_claim": false, "function_used": "maker_fill_simulator.standardize_shadow_cache", "shadow_sim_path": "fbq404_work/shadow_sim.parquet", "shadow_rows": 9989, "shadow_dates": 10, "shadow_sports": ["NBA", "NCAAB", "NHL"], "shadow_nfl_rows": 0, "standardized_rows": 9989, "maker_fill_simulator_loaded": true, "maker_fee_ceil_fn": true, "maker_as_pass": false, "note": "shadow_sim.parquet has zero NFL rows (sports NBA/NCAAB/NHL); maker simulation cannot be estimated for NFL same-player props. Diagnostic only; no maker ROI/EDGE claim.", "ok": true}`.
- shadow_sim.parquet has zero NFL rows; maker simulation cannot be estimated for NFL player props; diagnostic only, no maker ROI/EDGE claim.

## 10. Frozen evaluator + blind recompute (primary F2 OOS panel)
- primary panel=rec_yds_oo|HNB_RESID_STRUCT|vs_B1_MARKET_CLOSE; preds_rows=2437; metrics={"n": 2437, "hit_rate": 0.48173984407057857, "brier": 0.24832020555762127, "brier_model": 0.24832020555762127, "brier_market": 0.24966667282195448, "brier_skill_vs_market": 0.005393059670777189, "log_loss": 0.6897302602287226, "log_loss_market": 0.6924569882996116, "roi_pre_fee": -0.036516610716549, "roi_post_fee": -0.07357380102759763, "p_value_roi_post_fee_le0": 0.9995002498750625}
- blind_recompute result=PROMOTE_OK n_recomputed=2437 (reproduction consistency check only; NO EDGE gate unchanged because F3 Kalshi-mid/real-ask gates are absent/failed)
- Frozen-evaluator ROI compares p_model with the B1 marginal fair as a reproduction diagnostic; that fair is NOT a real combo ask, so it is not a synthetic-ask ROI claim and is not used for EDGE.
- Temp prediction dumps were deleted after evaluation per non-winner disk hygiene.

## 11. Why this misses & next hypothesis
- **Why:** No certifiable EDGE/DEPLOYABLE FIX: mandatory gate requires strictly beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered CI<0, BH q<=0.05) AND positive F3 real-ask taker or fill-conditional maker ROI on 15+ ET dates. NFL player-prop Kalshi mid is absent historically and in F3; quote_time_log has zero NFL player-prop rows; results.jsonl has zero NFL rows; derived kalshi_2026 props cover 5 ET dates with zero settled outcomes; shadow_sim has zero NFL rows. Causal WOPR x pass-funnel receiving yardage PMFs are evaluated on F1/F2 real-vig B1_market_close only and cannot clear the dual-baseline + 15-date real-ask F3 gate.
- **Next:** Acquire historical real-vig/real-mid NFL player-prop closing prices and 15+ ET-date settled real Kalshi NFL prop asks (plus shadow maker quotes with NFL rows), then re-run the causal WOPR x pass-funnel Hurdle-NB x PBP per-catch FFT vs BOTH B1_market_close and Kalshi mid with a pre-registered receiving cell and true 2-leg RFQ quotes.

## 12. Limitations & artifacts
- No historical 2023-26 Kalshi mid or F3 settled NFL player-prop asks exist locally; F1/F2 probability gates use real-vig book_contract B1_market_close, and F3 NFL-prop real-ask 15+ date gate fails.
- Receiving per-touch shape uses PBP catch events and a causal empirical-Bayes catch probability from prior target/reception EWM; early non-market audit seasons 2021-2023 fall back to PBP 2023 structural shape (disclosed).
- Rush_Att has no real-vig market leg locally; the same-player Rush_Att+Rush_Yds cell uses the model's own Hurdle-NB carries proxy marginal (flagged B1_PROXY_COMPOSITE).
- Maker shadow cache covers NBA/NCAAB/NHL only (0 NFL rows) so maker fill-conditional results cannot qualify EDGE/DEPLOYABLE_FIX.
- Derived kalshi_2026 props span Dec 24-28 (5 ET dates) and have zero settled outcomes; pricing diagnostic only, no ROI claim.
- Script: `fbq693_nfl_f3_receiver_air_yards_share_vs_pass_funnel_defense.py`; JSON: `fbq693_nfl_f3_receiver_air_yards_share_vs_pass_funnel_defense.json`; Report: `fbq693_nfl_f3_receiver_air_yards_share_vs_pass_funnel_defense.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Zero live wiring, zero bets/API/secrets; zero SQLite opened; all new files inside research/freebuff_runs/.
