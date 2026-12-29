# FBQ-634 - V-402a NFL Script Pair: Heavy-Favorite RB1 Rush-Yds YES + Underdog/Lopsided-Script Opposing QB/RB Mirror Pair

- Generated: 2026-12-26T05:17:21.214766+00:00
- Verdict: **NO EDGE**; EDGE=False; DEPLOYABLE_FIX=False
- Scope: research only; read-only derived parquet/csv/json; zero SQLite opened; no bets/APIs/live wiring/credentials; no git commit/push.

## Executive summary / verdict reason

Strict EDGE/DEPLOYABLE_FIX gates require beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 plus positive net-of-fee real-ask ROI on 15+ ET dates of Dec-2026 F3. Historical Kalshi mid and historical player_pass_yds real-vig quotes are absent locally; F3 NFL player-prop real asks cover only 5 ET dates with 1 settled game (HOU-PHI) and zero NFL player-prop rows in quote_time_log/results.jsonl. The strict dual-baseline and 15+ ET-date F3 gates are therefore structurally unavailable, so no EDGE/DEPLOYABLE_FIX can be certified; verdict NO EDGE. Numerical F1/F2 results vs B1_market_close and F3 pricing diagnostics are reported honestly below.

## Mandatory guardrails / data audit

- Historical book real-vig rows: n=41038 (seasons {2023: 12629, 2024: 13825, 2025: 14584}); translated_main_fair rows used=0 (audited=0); book overround mean=1.0666; fair==ask-decimal rate=0.0000 (real-vig, not synthetic ask).
- Historical player_pass_yds real-vig rows=0; historical Kalshi mid available=False; 2020-2022 market closes available=False.
- Historical ET date joins: gid->nflverse gameday ET mismatches=0; Nov 28-29 rows excluded hist=257, F3=0.
- Kalshi 2026 derived props: rows=3725, games=16, ET dates=['2026-12-24', '2026-12-25', '2026-12-26', '2026-12-27', '2026-12-28'] (UTC->ET mismatch=0).
- F3 global quote_time_log coverage: rows=3009984, tickers=66491, ET dates=24, Nov28-29 rows=0; NFL series=[{'series': 'KXNFLSPREAD', 'n': 68734, 'tickers': 1002}, {'series': 'KXNFLTOTAL', 'n': 50768, 'tickers': 741}, {'series': 'KXNFLGAME', 'n': 5344, 'tickers': 78}]; NFL player-prop quote rows=0.
- results.jsonl: rows=30802, NFL rows=0; settled week-16 NFL games in weekly stats=['2026_16_HOU_PHI']; F3 NFL-prop 15+ ET-date gate=False.
- Weather F3: games with pregame weather=4, missing=12, high-wind (>=15 mph) games=[]; detail={'2026_16_HOU_PHI': {'wind_f3_mph': 13.0, 'temp_f3': 56.5, 'precip_f3': 0.4, 'wind_f3_early_mph': 13.1, 'temp_f3_early': 56.3, 'weather_snapshot': 'weather_401873140_20261224T1101Z.json', 'early_weather_snapshot': 'weather_401873140_20261223T1437Z.json', 'event_id': '401873140', 'kickoff_utc': '2026-12-25 01:15:00+00:00', 'weather_source_fetched_utc': '2026-12-24T11:01:00+00:00', 'weather_early_fetched_utc': '2026-12-23T14:37:00+00:00'}, '2026_16_GB_CHI': {'wind_f3_mph': 14.5, 'temp_f3': 28.3, 'precip_f3': 0.0, 'wind_f3_early_mph': 16.5, 'temp_f3_early': 27.0, 'weather_snapshot': 'weather_401873141_20261225T0708Z.json', 'early_weather_snapshot': 'weather_401873141_20261224T1102Z.json', 'event_id': '401873141', 'kickoff_utc': '2026-12-25 18:00:00+00:00', 'weather_source_fetched_utc': '2026-12-25T07:08:00+00:00', 'weather_early_fetched_utc': '2026-12-24T11:02:00+00:00'}, '2026_16_BUF_DEN': {'wind_f3_mph': 7.0, 'temp_f3': 53.6, 'precip_f3': 0.0, 'wind_f3_early_mph': 1.6, 'temp_f3_early': 55.7, 'weather_snapshot': 'weather_401873142_20261225T0708Z.json', 'early_weather_snapshot': 'weather_401873142_20261224T1102Z.json', 'event_id': '401873142', 'kickoff_utc': '2026-12-25 21:30:00+00:00', 'weather_source_fetched_utc': '2026-12-25T07:08:00+00:00', 'weather_early_fetched_utc': '2026-12-24T11:02:00+00:00'}, '2026_16_LA_SEA': {'wind_f3_mph': 5.6, 'temp_f3': 41.5, 'precip_f3': 0.0, 'wind_f3_early_mph': 8.9, 'temp_f3_early': 41.2, 'weather_snapshot': 'weather_401873143_20261225T0708Z.json', 'early_weather_snapshot': 'weather_401873143_20261224T1102Z.json', 'event_id': '401873143', 'kickoff_utc': '2026-12-26 01:15:00+00:00', 'weather_source_fetched_utc': '2026-12-25T07:08:00+00:00', 'weather_early_fetched_utc': '2026-12-24T11:02:00+00:00'}}.
- RFQ audit: 1855 rows (809 with legs); 2-leg NFL rows=0; pair occurrences={'RB_RB': 10, 'QB_RB_same_team': 0, 'QB_RB_any': 9}; direct 2-leg script-pair quotes=0; H29 cut=1.0854.
- Maker: shadow_sim.parquet has zero NFL rows (10 ET dates NBA/NCAAB/NHL); fill-conditional maker simulation cannot be estimated; diagnostic only. shadow_dates=10, nfl_rows=0, maker_roi_claim=False.

## Historical pair (a): Favorite RB1 Rush-Yds YES + Opposing RB1 Rush-Yds NO

- Rows=383, games=383, ET dates=116, by season={2023: 111, 2024: 132, 2025: 140}; hit rate=0.2689, mean B1 independent product=0.2493; drops={'no_modal_rb1': 0, 'no_fav_dog_rb1': 170, 'dnp': 4, 'push': 0, 'nov_excl': 2, 'bad_market': 0, 'date_missing': 0}.
- Baseline B1_market_close = real-vig consensus_main independent product p_fav*(1-p_dog). Negative delta = model beats baseline. Kalshi mid is absent historically (strict dual-baseline gate=False).

| fold | model | n | hit | Brier base | Brier model | dBrier | CI gid | CI date | q_BH Brier | dLL | q_BH LL |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | COP_GAUSS | 132 | 0.2348 | 0.1800 | 0.1802 | 0.0003 | [-0.0009, 0.0014] | [-0.0010, 0.0015] | 0.0750 | 0.0008 | 0.0750 |
| F1 | CTX | 132 | 0.2348 | 0.1800 | 0.1781 | -0.0019 | [-0.0129, 0.0101] | [-0.0122, 0.0076] | 0.0750 | -0.0055 | 0.0750 |
| F1 | SCRIPT | 132 | 0.2348 | 0.1800 | 0.1803 | 0.0003 | [-0.0153, 0.0159] | [-0.0141, 0.0127] | 0.0750 | 0.0040 | 0.0750 |
| F1 | T2735U | 132 | 0.2348 | 0.1800 | 0.1826 | 0.0026 | [-0.0077, 0.0134] | [-0.0058, 0.0105] | 0.0750 | 0.0089 | 0.0750 |
| F1 | FULL | 132 | 0.2348 | 0.1800 | 0.1821 | 0.0022 | [-0.0192, 0.0235] | [-0.0168, 0.0172] | 0.0750 | 0.0163 | 0.0750 |
| F2 | COP_GAUSS | 140 | 0.3214 | 0.2238 | 0.2227 | -0.0011 | [-0.0023, 0.0001] | [-0.0022, 0.0000] | 0.0750 | -0.0029 | 0.0750 |
| F2 | CTX | 140 | 0.3214 | 0.2238 | 0.2286 | 0.0049 | [-0.0062, 0.0165] | [-0.0080, 0.0177] | 0.0750 | 0.0193 | 0.0750 |
| F2 | SCRIPT | 140 | 0.3214 | 0.2238 | 0.2217 | -0.0021 | [-0.0214, 0.0149] | [-0.0151, 0.0124] | 0.0750 | 0.0004 | 0.0750 |
| F2 | T2735U | 140 | 0.3214 | 0.2238 | 0.2186 | -0.0051 | [-0.0169, 0.0069] | [-0.0156, 0.0056] | 0.0750 | -0.0090 | 0.0750 |
| F2 | FULL | 140 | 0.3214 | 0.2238 | 0.2222 | -0.0016 | [-0.0250, 0.0209] | [-0.0200, 0.0165] | 0.0750 | 0.0055 | 0.0750 |

Mirror cell (fav RB1 NO + opp RB1 YES) and creative univariate T2735U results are in the JSON (`historical_pair_a.folds`, `creative_summary`).

Top creative T2735U univariate WF cells (by dBrier):
| fold | feature | n | dBrier | dLL | q_BH Brier | q_BH LL |
|---|---|---|---|---|---|---|
| F2 | cre_implied_x_fav_rb | 140 | -0.0058 | -0.0149 | 0.0750 | 0.0750 |
| F2 | cre_carries_diff | 140 | -0.0046 | -0.0120 | 0.1000 | 0.0750 |
| F2 | cre_fav_clock | 140 | -0.0035 | -0.0109 | 0.0750 | 0.0750 |
| F1 | cre_implied_x_fav_rb | 132 | -0.0030 | -0.0083 | 0.0750 | 0.0750 |
| F2 | cre_lowtotal_x_gap | 140 | -0.0017 | -0.0039 | 0.0750 | 0.0750 |
| F1 | cre_rz_share_diff | 132 | -0.0016 | -0.0044 | 0.0750 | 0.0750 |
| F2 | cre_dog_chase | 140 | -0.0013 | -0.0035 | 0.0750 | 0.0750 |
| F2 | cre_rz_share_diff | 140 | -0.0012 | -0.0022 | 0.0750 | 0.0750 |

## Historical pair (b): High-Wind QB Pass-Yds NO + same-team RB1 Rush-Yds YES

- IMPORTANT: historical player_pass_yds real-vig quotes are absent locally; the QB leg uses a strictly causal prior-5 passing-yards line and normal strawman probability. This baseline is NOT B1_market_close and NOT Kalshi mid; all pair (b) formal tests are flagged claimable=False.
- Rows=752, games=493, wind>=15 rows=53 (by season={2023: 12, 2024: 18, 2025: 23}); wind missing rows=260; hit rate=0.2832; drops={'no_qb': 0, 'no_rb': 173, 'dnp': 175, 'push': 4, 'nov_excl': 3, 'bad_actual': 0, 'qb_prior_missing': 0}.
| fold | model | n | hit | Brier straw | Brier model | dBrier | CI gid | CI date | dLL |
|---|---|---|---|---|---|---|---|---|---|
| F1 | COP_GAUSS | 254 | 0.2874 | 0.2058 | 0.2049 | -0.0009 | [-0.0028, 0.0009] | [-0.0028, 0.0011] | -0.0023 |
| F1 | CTX_WIND | 254 | 0.2874 | 0.2058 | 0.2103 | 0.0045 | [-0.0023, 0.0121] | [-0.0029, 0.0113] | 0.0158 |
| F1 | SCRIPT_WIND | 254 | 0.2874 | 0.2058 | 0.2061 | 0.0002 | [-0.0077, 0.0081] | [-0.0076, 0.0089] | 0.0036 |
| F1 | T2735U_WIND | 254 | 0.2874 | 0.2058 | 0.2122 | 0.0064 | [-0.0017, 0.0152] | [0.0000, 0.0140] | 0.0263 |
| F1 | FULL_WIND | 254 | 0.2874 | 0.2058 | 0.2098 | 0.0039 | [-0.0072, 0.0159] | [-0.0050, 0.0145] | 0.0179 |
| F1 | WIND15_SUBSET_FULL | 18 | 0.4444 | 0.2835 | 0.2464 | -0.0371 | [-0.0767, -0.0047] | [-0.0801, -0.0049] | -0.0887 |
| F2 | COP_GAUSS | 268 | 0.2948 | 0.2097 | 0.2085 | -0.0012 | [-0.0029, 0.0006] | [-0.0031, 0.0007] | -0.0030 |
| F2 | CTX_WIND | 268 | 0.2948 | 0.2097 | 0.2093 | -0.0003 | [-0.0049, 0.0041] | [-0.0051, 0.0046] | 0.0001 |
| F2 | SCRIPT_WIND | 268 | 0.2948 | 0.2097 | 0.2099 | 0.0003 | [-0.0090, 0.0098] | [-0.0093, 0.0104] | 0.0004 |
| F2 | T2735U_WIND | 268 | 0.2948 | 0.2097 | 0.2073 | -0.0023 | [-0.0067, 0.0018] | [-0.0068, 0.0025] | -0.0052 |
| F2 | FULL_WIND | 268 | 0.2948 | 0.2097 | 0.2100 | 0.0003 | [-0.0109, 0.0111] | [-0.0106, 0.0121] | -0.0005 |
| F2 | WIND15_SUBSET_FULL | 23 | 0.4348 | 0.2799 | 0.2871 | 0.0072 | [-0.0417, 0.0560] | [-0.0389, 0.0553] | 0.0462 |

## F3 Dec-2026 real Kalshi asks (week 16 derived props)

- Pair (a) F3 rows=10, games=10, ET dates=4, settled rows=1, settled dates=1; model=FULL_2023_2025_fit.
- Pair (a) pricing diagnostic: mean Kalshi-mid independent product=0.2520, mean model p=0.2617, mean combo ask (cut 1.0854)=0.2872, rows model p > combo ask=5.

| cut | n | ET dates | ROI post-fee | CI gid | CI date | p(ROI<=0) | claimable 15+ |
|---|---|---|---|---|---|---|---|
| cut_1.0854 | 1 | 1 | -1.0000 | - | - | - | False |
| cut_1.0 | 1 | 1 | -1.0000 | - | - | - | False |

- Pair (b) F3 high-wind rows=2, games=1, settled rows=0; primary latest-pregame high-wind games=[] (rows=0); earliest-pregame snapshot high-wind games=['2026_16_GB_CHI'] (rows=2); 12 of 16 games lack pregame weather in local snapshots.
- Pair (b) F3 detail: [{'gid': '2026_16_GB_CHI', 'team': 'CHI', 'qb': 'Caleb Williams', 'rb': 'Kyle Monangai', 'qb_line': 249.5, 'rb_line': 49.5, 'pB1_mid': 0.268375, 'combo_ask_cut': 0.2969654399999999, 'wind_f3_mph': 16.5}, {'gid': '2026_16_GB_CHI', 'team': 'GB', 'qb': 'Jordan Love', 'rb': 'Josh Jacobs', 'qb_line': 274.5, 'rb_line': 59.5, 'pB1_mid': 0.24252499999999996, 'combo_ask_cut': 0.2746062, 'wind_f3_mph': 16.5}]

## Multiplicity, frozen evaluator, gates

- Formal tests=100, BH q<=0.05=0, Holm q<=0.05=0; B=2000 gid/ET-date clustered bootstrap.
- Pair (a) beats B1_market_close on both F1 & F2 both metrics: False; strict dual-baseline available=False; F3 real-ask ROI 15+ ET dates pass=False.
- Frozen evaluator: {"variant": "FBQ634_F2_FAV_RB1_YES_OPP_RB1_NO_FULL_VS_B1", "preds_rows": 140, "metrics": {"n": 140, "hit_rate": 0.32142857142857145, "brier": 0.22217182530276616, "log_loss": 0.6478216409398325, "brier_model": 0.22217182530276616, "brier_market": 0.22375632201723403, "brier_skill_vs_market": 0.0070813494795728404, "roi_post_fee": 0.19188011202524882, "p_value_roi_post_fee_le0": 0.09695152423788106}, "note": "frozen_evaluator roi_post_fee uses the B1 consensus probability as entry price for reproducibility only; it is NOT a real-ask ROI claim; blind_recompute PROMOTE_OK/reproduction is a numeric check only."}
- Note: frozen_evaluator `roi_post_fee` uses the B1 consensus probability as entry price for reproducibility only; it is NOT a real-ask ROI claim. blind_recompute result is a numeric reproduction check only.
- Blind recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 140, "split": {"status": "CLEAN", "checks": ["dates parseable (2025-09-07 .. 2026-01-04)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 140, "claimed": 140.0, "units": "count", "recomputed": 140, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.32142857142857145, "claimed": 0.32142857142857145, "units": "fraction", "recomputed": 0.32142857142857145, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.2221718253027661
- Gates: {"historical_realvig_consensus_available": true, "historical_kalshi_mid_available": false, "historical_pass_yds_realvig_available": false, "f3_global_15plus_et_dates_gate": true, "f3_nfl_prop_15plus_et_dates_gate": false, "strict_dual_baseline_F1_F2_available": false, "hist_pair_a_beats_B1_all_folds_both_metrics": false, "f3_pair_a_real_ask_roi_15plus_pass": false, "maker_claim_allowed": false, "EDGE": false, "DEPLOYABLE_FIX": false}

## Artifacts / guardrails

- Script: `/workspace/master-betting/research/freebuff_runs/fbq634_v402a_nfl_lopsided_script_opp_qb_no_fav_rb_yes_pair.py`
- JSON: `/workspace/master-betting/research/freebuff_runs/fbq634_v402a_nfl_lopsided_script_opp_qb_no_fav_rb_yes_pair.json`
- MD: `/workspace/master-betting/research/freebuff_runs/fbq634_v402a_nfl_lopsided_script_opp_qb_no_fav_rb_yes_pair.md`
- Temp prediction CSV/JSON dumps were deleted after frozen_evaluator/blind_recompute; no SQLite opened/written; no live wiring/bets/APIs/secrets; no git commit/push.
