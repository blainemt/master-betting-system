# FBQ-888 — Meta-label classifier for when the Kalshi mid is wrong (market-microstructure features)

Generated: 2026-12-28T21:56:41.906302+00:00. Research only. Read-only quote/parquet/jsonl inputs (no SQLite opened/written in this run; no bets/RFQs/trading APIs/secrets/live wiring; new files only inside `research/freebuff_runs/`).

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: moderate-high on the fixed Dec-2026 window; low for 2027 generalization.
- **Strongest counterargument first:** The meta-label selection cannot beat the fee hurdle: primary selected ROI is -2.76% (n=20330), vs all-entry baseline -4.42%, and it fails to beat price-matched random entries (p_vs_placebo=0.6035551497175017); the fixed test window has only 12 ET dates (<15), so EDGE is unreachable by construction. Market microstructure features merely re-rank prices already in the mid; selecting them adds overfitting risk without fee-adjusted edge.
- **Why it missed / what passed:** primary selected rule `calibrated_p_model > ask + exact_taker_fee (edge_pred > 0)`: n=20330 over 12 ET dates, hit 57.46%, mean ask 0.576, ROI -2.76%, game-clustered 95% CI [-0.04021739149066058, -0.014661136866420049], ET-date-clustered 95% CI [-0.04281092028685939, -0.016873996179545755]; placebo delta -0.053 c/contract, p=0.6035551497175017. Gate failures: selected_bets_et_dates_ge_15, test_et_dates_ge_15, oos_roi_positive, game_clustered_ci_lb_gt_0, date_clustered_ci_lb_gt_0, any_primary_cell_bh_and_holm_sig_positive, model_beats_mid_brier_and_logloss, model_beats_market_close_brier_and_logloss, model_beats_market_close_ask_brier_and_logloss.
- **Fixed split:** train 65454 entries / 8 ET dates (2026-12-03..2026-12-10); test 114606 entries / 12 ET dates (2026-12-11..2026-12-27); game overlap=0; test dates=2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-25, 2026-12-26, 2026-12-27. Full quote_time_log+results settled panel spans 22 ET dates (2026-12-03..2026-12-27); 14 settled dates after Dec 10, only 12 with target-bin entries (Dec 14/19 have only far-pregame quotes), below 15-date gate.

## 1. Data audit and guardrails

- Quote log files: 584; results.jsonl yes/no tickers: 33925; entry rows: 180060 over 20 ET dates (2026-12-03..2026-12-27); series: {'KXNCAAMBTOTAL': 36446, 'KXNCAAMBSPREAD': 31322, 'KXNBAREB': 26972, 'KXNBAPTS': 24942, 'KXNBA3PT': 24788, 'KXNBAAST': 18468, 'KXNHLPTS': 15002, 'KXNCAAMBGAME': 2120}.
- F3 coverage: full quote_time_log + results.jsonl settled panel spans 22 ET dates (>=15) and 67,472 settled ticker-sides (33,736 tickers); PASS. But the fixed OOS window after Dec 10 has 14 settled ET dates and only 12 dates with target-bin entry-panel rows (Dec 14/19 have only far-pregame quotes, no 0-270m entries), so `test_et_dates_ge_15=False`.
- Guardrails: `translated_main_fair` rows used=0; real Kalshi bid/ask only; exact taker fee `ceil(0.07*p*(1-p)*100)/100`; spread <= 0.05; DNP/void excluded (settled yes/no only); ET slate_date from `game_start_utc` -> America/New_York; Nov 28-29 rows=0; no SQLite writes; no maker-ROI claim; no naive independent product baseline; no nth-root smear; chronological fixed split with zero game overlap.

## 2. Methods

- **Universe / label:** one row per (Kalshi ticker-side, horizon stratum 30/60/90/180/15m) with real Kalshi bid/ask, spread <= 0.05, pregame, settled yes/no; label y=1 if ask-side net return after exact taker fee > 0 (equals hit except ask+fee>=1). Profit = hit - ask - fee; ROI = sum(profit)/sum(ask+fee).
- **Primary model:** monotonic LightGBM (100 trees, num_leaves 15, min_child_samples 200, subsample 0.8) on market-only features: mid, spread, rel_spread, minutes_to_tip, depth imbalance, log volume/OI, pre-entry price-path drift/volatility proxies (mid_drift_60/30, prev_drift, spread_change_60, sec_since_prev, n_prior_quotes), book-vs-Kalshi gap (sharp open prop consensus, pre-entry only), book depth/dispersion, one-hot series. No served model_p in the primary feature set.
- **Calibration and walk-forward:** expanding WF by ET date (train all dates < test date, fixed initial train 2026-12-03..2026-12-10, test 2026-12-11..latest settled date); raw scores isotonic-calibrated on chronological inner OOF folds; selection rule calibrated p_model > ask + exact taker fee.
- **Coverage-ROI curve:** top 1/2/5/10/20/30/50% by predicted edge and edge thresholds > 0..8c; each cell compared to a price-matched placebo (same ask-cent counts, stratified random expectation/variance, one-sided z/p), with game- and ET-date-clustered bootstrap 95% CIs; BH and Holm across every cell tested.
- **Feature discovery:** invented and WF-tested new candidates from local box/game/injury/market tables: opponent trailing-5-game defensive allowance relative to league (box), player trailing-5-game minutes volatility (box), team back-to-back from games table, NBA teammates-out count from injury snapshots (latest before entry), plus pre-entry price path, book-gap, trailing stat residual, minutes trend, starter, rest/games-last-4. Symmetric features are identical across the yes/no sides of a ticker and cancel exactly in a pooled antisymmetric logistic model, so each candidate is tested in side-oriented form (price drift/depth/book gap are side-antisymmetric and used as-is; symmetric box/game features are multiplied by side sign +1 yes / -1 no), so one pooled coefficient measures the side-conditional effect. Each tested with WF incremental logistic calibration (delta Brier/logloss, game/date cluster-t p) and tail selection vs price-matched placebo; BH/Holm global.
- **Historical analog:** real-vig multi-book consensus_main from `data/odds_hist.db` prop_lines via GH-029 panels, seasons 2023-24..2025-26, per-book consensus dedup (nb>=3, no conflict flags), both sides constructed; expanding season WF (2024-25 train 2023-24; 2025-26 train 2023-24+2024-25); fee-free consensus ROI primary and exact taker fee sensitivity reported separately (no venue fee claim on consensus_main; no translated_main_fair rows).

## 3. Primary test baseline and model performance

- **All test entries baseline (real ask, exact fee, 1 contract):** n=114606, dates=12, hit 50.00%, mean ask 0.509, mean fee 1.43c, mean net -2.31c, ROI -4.42%, game CI [-0.0445438058678746, -0.04383636252074603], date CI [-0.04483914673252169, -0.0434566635873188].

| prob source | Brier | Log loss | ECE | mean p | hit |
|---|---|---|---|---|---|
| p_model | 0.1286 | 0.4144 | 0.0038 | 0.4998 | 0.5000 |
| mid | 0.1280 | 0.4113 | 0.0070 | 0.5000 | 0.5000 |
| ask | 0.1281 | 0.4119 | 0.0110 | 0.5089 | 0.5000 |
| mid_close | 0.1276 | 0.4100 | 0.0082 | 0.5000 | 0.5000 |
| ask_close | 0.1277 | 0.4107 | 0.0126 | 0.5102 | 0.5000 |
| model_p_raw | 0.1327 | 0.4277 | 0.0112 | 0.5000 | 0.5000 |

Calibration deltas (positive = candidate better; cluster p = max(date,game)):

| candidate | baseline | metric | mean delta | p_date | p_game | p_used |
|---|---|---|---|---|---|---|
| p_model | mid | brier | -0.00054 | 0.01671436497860931 | 0.013160630980382679 | 0.01671436497860931 |
| p_model | mid | log_loss | -0.00314 | 0.0065800445406050245 | 0.05445913541887975 | 0.05445913541887975 |
| p_model | mid_close | brier | -0.00100 | 0.0007336500462521644 | 5.907991085705909e-05 | 0.0007336500462521644 |
| p_model | mid_close | log_loss | -0.00447 | 0.0007130085278919243 | 0.011037707459038974 | 0.011037707459038974 |
| p_model | ask | brier | -0.00044 | 0.04316712121462476 | 0.04337071760702512 | 0.04337071760702512 |
| p_model | ask | log_loss | -0.00255 | 0.0180964992682202 | 0.10826725360288401 | 0.10826725360288401 |
| p_model | model_p_raw | brier | 0.00413 | 0.00039897987147819765 | 0.0035729650042312755 | 0.0035729650042312755 |
| p_model | model_p_raw | log_loss | 0.01325 | 0.0006737852648483662 | 0.009980240383767146 | 0.009980240383767146 |
| model_p_raw | mid | brier | -0.00468 | 0.0006469948993050822 | 0.0016616729092748931 | 0.0016616729092748931 |
| model_p_raw | mid | log_loss | -0.01639 | 0.0003282609307420311 | 0.0014097659727673791 | 0.0014097659727673791 |
| mid | mid_close | brier | -0.00045 | 0.01899285308647201 | 0.005576253859199338 | 0.01899285308647201 |
| mid | mid_close | log_loss | -0.00133 | 0.02726976752187303 | 0.004388325149997337 | 0.02726976752187303 |

## 4. Coverage-ROI curve vs price-matched placebo

| cell | n | dates | share | hit | mean ask | mean net c | ROI | game CI | date CI | placebo net c | delta c | p_placebo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary_top_1pct | 1146 | 12 | 1.00% | 57.59% | 0.572 | -1.55 | -2.63% | [-0.09386553238659348, 0.03978952369353849] | [-0.09206637891166511, 0.01641349335523423] | -0.871 | -0.682 | 0.7138700695999761 |
| primary_top_2pct | 2302 | 12 | 2.01% | 57.17% | 0.574 | -2.14 | -3.62% | [-0.08741728698012806, 0.013627086545217378] | [-0.0719906407534217, -0.004387528353496331] | -1.332 | -0.812 | 0.8459021712627639 |
| primary_top_5pct | 5735 | 12 | 5.00% | 57.96% | 0.582 | -2.01 | -3.36% | [-0.060684255413952504, -0.0062763105956053136] | [-0.058219589728174516, -0.015916789301684928] | -1.512 | -0.502 | 0.8579413019752952 |
| primary_top_10pct | 11473 | 12 | 10.01% | 59.30% | 0.594 | -1.70 | -2.79% | [-0.04723397926275485, -0.00969304065657352] | [-0.04207341717601251, -0.012865551128546381] | -1.382 | -0.321 | 0.8586556177049267 |
| primary_top_20pct | 22926 | 12 | 20.00% | 58.52% | 0.588 | -1.77 | -2.93% | [-0.042642201680514566, -0.01626280131773673] | [-0.042668074440573994, -0.01822338290410458] | -1.613 | -0.155 | 0.800711266023739 |
| primary_top_30pct | 34464 | 12 | 30.07% | 57.13% | 0.574 | -1.67 | -2.83% | [-0.03802368976444479, -0.017796791516925863] | [-0.03957917613181221, -0.020421693769462693] | -1.734 | 0.067 | 0.30911079497288774 |
| primary_top_50pct | 57421 | 12 | 50.10% | 55.72% | 0.562 | -1.87 | -3.25% | [-0.03865692001544545, -0.026520372923322787] | [-0.037583726099162884, -0.026797856214858633] | -1.855 | -0.019 | 0.5849087626359596 |
| primary_edge_gt_000 | 20330 | 12 | 17.74% | 57.46% | 0.576 | -1.63 | -2.76% | [-0.03917855504435476, -0.014055571549744326] | [-0.04168737380407213, -0.016690738656642806] | -1.580 | -0.053 | 0.6035551497175017 |
| primary_edge_gt_005 | 14523 | 12 | 12.67% | 59.10% | 0.592 | -1.69 | -2.78% | [-0.04361334577834248, -0.012936122896418647] | [-0.04291677417937919, -0.015617895151776515] | -1.460 | -0.232 | 0.821480060230915 |
| primary_edge_gt_010 | 9668 | 12 | 8.44% | 57.07% | 0.573 | -1.90 | -3.22% | [-0.052564247738487335, -0.011056882238954107] | [-0.05185440160760212, -0.014844264685465467] | -1.423 | -0.474 | 0.9216477345458367 |
| primary_edge_gt_020 | 4525 | 12 | 3.95% | 58.19% | 0.582 | -1.81 | -3.01% | [-0.061688002727129196, 0.0016542399281418553] | [-0.070633030033983, -0.004559950104053271] | -1.476 | -0.330 | 0.7303815057950058 |
| primary_edge_gt_030 | 2443 | 12 | 2.13% | 58.53% | 0.581 | -1.42 | -2.37% | [-0.06906304341018996, 0.023910931787522655] | [-0.056685982160412596, 0.013088787160583855] | -1.293 | -0.126 | 0.565168602087962 |
| primary_edge_gt_050 | 754 | 12 | 0.66% | 59.02% | 0.567 | 0.38 | 0.65% | [-0.07950017190232772, 0.09045363917440116] | [-0.06879927743280742, 0.07917074200639232] | -0.522 | 0.901 | 0.2799621662558669 |
| primary_edge_gt_080 | 75 | 10 | 0.07% | 49.33% | 0.507 | -3.40 | -6.45% | [-0.3192529195328747, 0.20786623627597517] | [-0.34318248770312526, 0.23341045335331578] | -0.206 | -3.194 | 0.7192643581180553 |

Primary pre-specified rule `calibrated_p_model > ask + exact_taker_fee (edge_pred > 0)`: n=20330 over 12 dates, hit 57.46%, mean ask 0.576, ROI -2.76%, game CI [-0.04021739149066058, -0.014661136866420049], date CI [-0.04281092028685939, -0.016873996179545755], placebo p=0.6035551497175017.

## 5. Feature discovery (new candidate variables from local tables)

Coverage:

| feature | nonnull | pct | train nonnull | test nonnull |
|---|---|---|---|---|
| mid_drift_60 | 176592 | 98.1% | 64522 | 112070 |
| prev_drift | 178728 | 99.3% | 65110 | 113618 |
| depth_imb_log | 180060 | 100.0% | 65454 | 114606 |
| book_gap | 3402 | 1.9% | 0 | 3402 |
| trail5_stat_resid | 109388 | 60.8% | 34120 | 75268 |
| opp_def_rel | 106342 | 59.1% | 32810 | 73532 |
| player_min_vol | 108904 | 60.5% | 33930 | 74974 |
| player_min_trend | 109388 | 60.8% | 34120 | 75268 |
| starter_last | 94404 | 52.4% | 26418 | 67986 |
| team_rest_days | 110172 | 61.2% | 34422 | 75750 |
| team_b2b | 110172 | 61.2% | 34422 | 75750 |
| team_games_last4 | 110172 | 61.2% | 34422 | 75750 |
| inj_team_out | 95170 | 52.9% | 26714 | 68456 |

WF incremental calibration (base logistic mid + served model_p vs + feature):

| feature | n_oos | dates | dBrier | p_brier | dLogLoss | p_logloss |
|---|---|---|---|---|---|---|
| mid_drift_60 | 112070 | 12 | -0.00001 | 0.8601090916046814 | -0.00003 | 0.8381849906728175 |
| prev_drift | 113618 | 12 | 0.00000 | 0.9569896051191384 | 0.00000 | 0.9977840453192154 |
| depth_imb_log | 114606 | 12 | -0.00001 | 0.8649013011279237 | -0.00001 | 0.8926639433141113 |
| book_gap | SKIPPED | - | - | - | - | - |
| trail5_stat_resid | 75268 | 12 | -0.00008 | 0.26655837911130925 | -0.00028 | 0.2485536859544804 |
| opp_def_rel | 73532 | 12 | -0.00001 | 0.9457203462457487 | -0.00002 | 0.9719191453509998 |
| player_min_vol | 74974 | 12 | 0.00002 | 0.8268180247637503 | 0.00005 | 0.8831895710511711 |
| player_min_trend | 75268 | 12 | 0.00002 | 0.39507234642320693 | 0.00005 | 0.5915075508782176 |
| starter_last | 67986 | 12 | -0.00010 | 0.4286354801796413 | -0.00033 | 0.39976977336108854 |
| team_rest_days | 75750 | 12 | -0.00004 | 0.395402281470302 | -0.00011 | 0.3944314655549827 |
| team_b2b | 75750 | 12 | -0.00001 | 0.8445846342499587 | -0.00004 | 0.7469274807228334 |
| team_games_last4 | 75750 | 12 | -0.00013 | 0.26338910444551655 | -0.00043 | 0.22025683042117353 |
| inj_team_out | 68456 | 12 | -0.00008 | 0.4656489686250935 | -0.00026 | 0.39812545516244463 |

Feature-tail selection (initial-train q20/q80 threshold -> OOS test, price-matched placebo):

| feature | tail | thr | n_flag | flag mean net c | flag ROI | baseline ROI | delta c | p_placebo |
|---|---|---|---|---|---|---|---|---|
| opp_def_rel | low | -0.09465 | 12472 | -2.53 | -4.98% | -4.31% | -0.316 | 0.857243545789131 |
| opp_def_rel | high | 0.09465 | 12472 | -1.95 | -3.64% | -4.31% | 0.340 | 0.125664311054003 |
| player_min_vol | low | -3.701 | 19897 | -1.48 | -2.36% | -4.32% | 0.620 | 0.0021903651991377338 |
| player_min_vol | high | 3.701 | 19897 | -3.08 | -7.37% | -4.32% | -0.654 | 0.9986794514204308 |
| team_b2b | low | 0 | 70069 | -2.14 | -4.03% | -4.31% | 0.100 | 0.0038730814453021845 |
| team_b2b | high | 0 | 70069 | -2.36 | -4.59% | -4.31% | -0.090 | 0.9916842300063017 |
| inj_team_out | low | -3 | 21489 | -1.48 | -2.40% | -4.31% | 0.665 | 0.0004973653446391779 |
| inj_team_out | high | 3 | 21489 | -3.05 | -7.09% | -4.31% | -0.684 | 0.9996501390914406 |
| mid_drift_60 | low | -0.005 | 26644 | -2.97 | -5.95% | -4.41% | -0.589 | 0.9987515225134695 |
| mid_drift_60 | high | 0.005 | 27009 | -1.79 | -3.02% | -4.41% | 0.469 | 0.007277229579228051 |

## 6. Historical analog on odds_hist consensus_main (2023-24..2025-26)

- Rows: 191300 side-rows, OOS 129874 side-rows over 381 ET dates / 1435 events. Real-vig multi-book consensus_main from data/odds_hist.db prop_lines via GH-029 panels (no translated_main_fair rows; no Kalshi venue fee in primary historical ROI; exact taker fee sensitivity reported separately, not a venue-fee claim).
- Season baselines: {"2024-25": {"n": 60822, "hit": 0.5, "mean_p": 0.5, "roi_nofee": 0.0, "roi_fee_sens": -0.03845849824866718}, "2025-26": {"n": 69052, "hit": 0.5, "mean_p": 0.5, "roi_nofee": 0.0, "roi_fee_sens": -0.0384615384615385}}
- Prob metrics (OOS pooled): {"p_model": {"brier": 0.24602784270177722, "log_loss": 0.6851243944807821, "ece": 0.00245503271130274, "mean_p": 0.5011714587908768, "hit": 0.5, "n": 129874}, "p_market": {"brier": 0.24584610232509782, "log_loss": 0.6847410659107037, "ece": 0.004015917422298299, "mean_p": 0.5, "hit": 0.5, "n": 129874}}
- Calibration delta (p_model vs consensus_main): [{"metric": "brier", "mean_delta": -0.00018174037667943144, "p_date": 0.044980780115157284, "p_game": 0.009376378566192781}, {"metric": "log_loss", "mean_delta": -0.0003833285700783445, "p_date": 0.05274510858984899, "p_game": 0.009681936330508893}]

| cell | n | dates | mean p_model | mean p_market | hit | ROI nofee | nofee date CI | nofee game CI | ROI fee-sens | p_placebo | delta c |
|---|---|---|---|---|---|---|---|---|---|---|---|
| hist_top_1pct | 1299 | 325 | 0.6277 | 0.5600 | 0.5858 | 4.61% | [-0.006110723859935286, 0.09043520462625092] | [-0.0003579269374517647, 0.09255968414045622] | 1.01% | 0.16958032822351543 | 1.099 |
| hist_top_5pct | 6494 | 375 | 0.5487 | 0.5099 | 0.5077 | -0.42% | [-0.027850053544637963, 0.02110723272762935] | [-0.02633360611437702, 0.01796907286831106] | -4.18% | 0.8553407757976774 | -0.607 |
| hist_top_10pct | 12987 | 379 | 0.5364 | 0.5057 | 0.5107 | 1.01% | [-0.006633595770610593, 0.027359940460997868] | [-0.008047414303868981, 0.026993799218718598] | -2.84% | 0.39433183979689335 | 0.106 |
| hist_top_20pct | 25975 | 381 | 0.5295 | 0.5063 | 0.5103 | 0.80% | [-0.00421969274671805, 0.020551452748265493] | [-0.004125406910065471, 0.019855733515889273] | -3.03% | 0.43890749157509223 | 0.040 |
| hist_top_50pct | 64937 | 381 | 0.5154 | 0.5020 | 0.5050 | 0.58% | [-0.0007139426026988753, 0.012103059778118114] | [-0.0004460602985257032, 0.01248033245579689] | -3.27% | 0.26604754776397643 | 0.079 |

## 7. Multiplicity

- Cells tested: 53 (with p: 53); global BH q<=0.05 hits: 1; global Holm<=0.05 hits: 1; min p: 0.0004973653446391779.
- By family: {"feature_tail": {"n": 10, "n_p": 10, "min_q_bh_family": 0.004973653446391779}, "feature_wf": {"n": 24, "n_p": 24, "min_q_bh_family": 0.9977840453192154}, "historical": {"n": 5, "n_p": 5, "min_q_bh_family": 0.5486343644688653}, "primary_coverage": {"n": 14, "n_p": 14, "min_q_bh_family": 0.9216477345458367}}
- Top cells: [{"cell_id": "feature_tail_inj_team_out_low", "family": "feature_tail", "p_value": 0.0004973653446391779, "estimate": 0.6649391704418173, "direction": "higher_better", "details": {"feature": "inj_team_out", "n_flag": 21489, "flag_roi": -0.024027720855110218, "orientation": "side-oriented"}, "q_bh_global": 0.02636036326587643, "p_holm_global": 0.02636036326587643, "q_bh_family": 0.004973653446391779, "p_holm_family": 0.004973653446391779}, {"cell_id": "feature_tail_player_min_vol_low", "family": "feature_tail", "p_value": 0.0021903651991377338, "estimate": 0.6197748914704145, "direction": "higher_better", "details": {"feature": "player_min_vol", "n_flag": 19897, "flag_roi": -0.023593879106590415, "orientation": "side-oriented"}, "q_bh_global": 0.058044677777149944, "p_holm_global": 0.11389899035516216, "q_bh_family": 0.010951825995688669, "p_holm_family": 0.019713286792239604}, {"cell_id": "feature_tail_team_b2b_low", "family": "feature_tail", "p_value": 0.0038730814453021845, "estimate": 0.10032402205519472, "direction": "higher_better", "details": {"feature": "team_b2b", "n_flag": 70069, "flag_roi": -0.040285682401517704, "orientation": "side-oriented"}, "q_bh_global": 0.06842443886700526, "p_holm_global": 0.1975271537104114, "q_bh_family": 0.012910271484340615, "p_holm_family": 0.030984651562417476}, {"cell_id": "feature_tail_mid_drift_60_high", "family": "feature_tail", "p_value": 0.007277229579228051, "estimate": 0.46884741803282703, "direction": "higher_better", "details": {"feature": "mid_drift_60", "n_flag": 27009, "flag_roi": -0.03017786947904252, "orientation": "as-is"}, "q_bh_global": 0.09642329192477167, "p_holm_global": 0.36386147896140253, "q_bh_family": 0.018193073948070126, "p_holm_family": 0.050940607054596354}, {"cell_id": "feature_tail_opp_def_rel_high", "family": "feature_tail", "p_value": 0.125664311054003, "estimate": 0.34002521729792373, "direction": "higher_better", "details": {"feature": "opp_def_rel", "n_flag": 12472, "flag_roi": -0.03639056747881691, "orientation": "side-oriented"}, "q_bh_global": 0.9996501390914406, "p_holm_global": 1.0, "q_bh_family": 0.251328622108006, "p_holm_family": 0.753985866324018}, {"cell_id": "hist_top_1pct", "family": "historical", "p_value": 0.16958032822351543, "estimate": 0.04605554105106959, "direction": "higher_better", "details": {"n": 1299, "n_dates": 325, "roi_fee_sens": 0.010054311690364512}, "q_bh_global": 0.9996501390914406, "p_holm_global": 1.0, "q_bh_family": 0.5486343644688653, "p_holm_family": 0.8479016411175772}, {"cell_id": "feature_wf_team_games_last4_log_loss", "family": "feature_wf", "p_value": 0.22025683042117353, "estimate": -0.0004265636967620834, "direction": "higher_better", "details": {"feature": "team_games_last4", "n": 75750, "n_dates": 12, "orientation": "side-oriented"}, "q_bh_global": 0.9996501390914406, "p_holm_global": 1.0, "q_bh_family": 0.9977840453192154, "p_holm_family": 1.0}, {"cell_id": "feature_wf_trail5_stat_resid_log_loss", "family": "feature_wf", "p_value": 0.2485536859544804, "estimate": -0.00027809334134620833, "direction": "higher_better", "details": {"feature": "trail5_stat_resid", "n": 75268, "n_dates": 12, "orientation": "side-oriented"}, "q_bh_global": 0.9996501390914406, "p_holm_global": 1.0, "q_bh_family": 0.9977840453192154, "p_holm_family": 1.0}, {"cell_id": "feature_wf_team_games_last4_brier", "family": "feature_wf", "p_value": 0.26338910444551655, "estimate": -0.00013055380416149287, "direction": "higher_better", "details": {"feature": "team_games_last4", "n": 75750, "n_dates": 12, "orientation": "side-oriented"}, "q_bh_global": 0.9996501390914406, "p_holm_global": 1.0, "q_bh_family": 0.9977840453192154, "p_holm_family": 1.0}, {"cell_id": "hist_top_50pct", "family": "historical", "p_value": 0.26604754776397643, "estimate": 0.005795374295927059, "direction": "higher_better", "details": {"n": 64937, "n_dates": 381, "roi_fee_sens": -0.03273636167021318}, "q_bh_global": 0.9996501390914406, "p_holm_global": 1.0, "q_bh_family": 0.5486343644688653, "p_holm_family": 1.0}]

## 8. Frozen evaluator verification

- frozen_evaluator.py eval on OOS taker table (real ask, stake=contract, --no-log): rc=0, input n=20330, variant=primary_meta_label_taker_selected, ROI post-fee=-0.027628760946667746, cluster 95% CI=[-0.0409087515228846, -0.014130757584200212], p_le0=1.0, Brier model/market=0.147963894134302/0.14678918347270045.

## 9. Gate checks and verdict rationale

- `n_bets_ge_50`: True
- `n_primary_bets`: 20330
- `primary_bets_et_dates`: 12
- `test_et_dates`: 12
- `selected_bets_et_dates_ge_15`: False
- `test_et_dates_ge_15`: False
- `oos_roi_positive`: False
- `game_clustered_ci_lb_gt_0`: False
- `date_clustered_ci_lb_gt_0`: False
- `any_primary_cell_bh_and_holm_sig_positive`: False
- `model_beats_mid_brier_and_logloss`: False
- `model_beats_market_close_brier_and_logloss`: False
- `model_beats_market_close_ask_brier_and_logloss`: False
- `historical_test_et_dates_ge_15`: True

### Next branches if NO EDGE / INCONCLUSIVE

1. Extend the settled quote-time panel to at least 15 OOS ET dates after Dec 10 (or start test later with an earlier train split), then re-run the same pre-specified meta-label with date-clustered CIs.
2. Test order-flow/book-gap features with complete multi-book prop coverage (open+intraday pre-entry) and push more of the signal into a price-matched placebo-adjusted EV, not just calibration.

## Artifacts / hygiene

- Script: `research/freebuff_runs/fbq888_ml_meta_label_mid_error_classifier.py`; metrics: `fbq888_ml_meta_label_mid_error_classifier.json`; report: `fbq888_ml_meta_label_mid_error_classifier.md`; OOS preds CSV kept=False (temp preds and work dir deleted after frozen_evaluator). No git-tracked report overwritten; no SQLite writes; no bets/RFQs/trading APIs/secrets; no git push.
