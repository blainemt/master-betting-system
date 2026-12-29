# FBQ-852 — RFQ quote/fill power analysis and forward logging spec

- Generated: 2026-12-28T01:16:56.019816+00:00
- **Verdict: DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True; process/logging fix only, no trading edge)
- **Confidence:** {"underpowered_diagnosis": "high", "required_n_estimates_from_parent_variances": "moderate (small parent cells, variance/ICC inferred from CIs)", "required_n_estimates_leg_roi_panel": "high for Dec-2026 panels (29,546 tickers, 20 ET dates)", "feature_discovery_no_edge": "moderate (low power by design; 2 variables, WF OOS)", "no_trading_edge": "high (no strategy ROI test passes; this study yields no alpha)"}
- **Parent studies:** SLQ-084/085/086 (all TOO SHORT)

## 1. Strongest counterargument (tested head-on)

> A logging spec does not create alpha; the tests may fail because the true effects are zero, not because samples are small. Current small-fill rate (~0.125-0.41 fills/day) is so low that even perfect logging needs tens to hundreds of ET dates for small effects, so a 'deployable fix' may only delay a NO EDGE verdict.

**Test:** Monte Carlo power vs n/dates using parent variances and verified Dec-2026 real-ask panels; dates-needed computed at current quote/fill rates; two new box/game candidate variables WF-tested.

**Result:** {"leg_roi_overall_plus5pct": 18, "leg_roi_overall_plus5pct_n": 26591, "haircut_0.10_dates_at_0.125_per_day": 512, "haircut_0.02_dates_at_0.125_per_day": 12104, "orderstat_1pct_lift_n_icc0_analytic_cell_target_97": 97, "orderstat_1pct_lift_min14date_n_at_40perday": 560, "padding_ev_0.10_dates": 83, "feature_candidates": 2, "feature_any_pass": false, "interpretation": "Logging is necessary but not sufficient. For small effects the required dates exceed feasible horizons; the spec therefore pre-registers stop rules and prioritizes paired/within-RFQ and mid-price cell tests that are feasible, and blocks maker claims without the FBQ-400 fill sim."}

## 2. Data verification and guardrails

| file | rows | expected | match | columns (first 8) |
|---|---:|---:|---|---|
| kalshi_pregame_snapshots.parquet | 3,028,906 | 3,028,906 | True | snapshot_id, sport, series, ticker, game_start_utc, minutes_to_tip, pregame, side |
| book_game_snapshots_dec.parquet | 1,515,041 | 1,515,041 | True | sport, snapshot_ts, event_id, commence_time, home_team, away_team, bookmaker, market |
| sharp_event_odds.parquet | 5,442,994 | 5,442,994 | True | sport, kind, snapshot_ts, commence_time, event_id, home_team, away_team, bookmaker |
| nba_games.parquet | 3,904 | 3,904 | True | sport, gid, date, start_utc, away, home, away_score, home_score |
| nhl_games.parquet | 4,547 | 4,547 | True | sport, gid, date, start_utc, away, home, away_score, home_score |
| nfl_games.parquet | 1,127 | 1,127 | True | game_id, gameday, away_team, home_team, away_score, home_score, location |
| nba_box_player_games.parquet | 6,579 | 6,579 | True | sport, game_id, date, team, pid, player, jersey, dnp |
| nhl_box_player_games.parquet | 17,712 | 17,712 | True | sport, game_id, date, team, pid, player, jersey, position |

- results.jsonl rows: **31,540**; real_kalshi_combos.jsonl rows: **2,229**.
- F3 coverage gate: quote_time_log 563 files / 3,254,726 rows / 72,962 tickers / 26 game ET dates; matched quote-results tickers 31,336; gate pass **True**.
- Guardrails: SQLite opened=False; translated_main_fair_used=0; maker_roi_claim=False; spread<=0.05; exact taker fee; ET slate_date via America/New_York; Nov 28-29 excluded; no raw UTC [:10] slicing; no bets/APIs/live processes.

## 3. Parent variance extraction

| parent test | n | n_days | m/day | mean | sd_ticket (implied) | sd_date_means | design effect | ICC_date |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SLQ-084 EV_padded_minus_unpadded | 34 | 7 | 4.86 | 0.1019 | 0.4036 | 0.3250 | 3.15 | 0.557 |
| SLQ-084 logW_padded_minus_unpadded | 34 | 7 | 4.86 | -0.0071 | 0.0106 | 0.0079 | 2.66 | 0.430 |
| SLQ-085 paired log lift best3-vs-single | 38 | 1 | — | — | sd=0.034895 | — | — | not estimable (1 day) |
| SLQ-086 haircut h 30min K=13-17 | 8 | 4 | 2.00 | 0.2955 | 0.1953 | 0.2048 | 2.20 | 1.000 |
| SLQ-086 haircut h 30min K=18-28 | 29 | 6 | 4.83 | 0.2254 | 0.1946 | 0.1859 | 4.41 | 0.889 |
| SLQ-086 haircut h 30min K=29+ | 55 | 7 | 7.86 | 0.2496 | 0.2776 | 0.2376 | 5.76 | 0.694 |

- SLQ-085 parent power targets: {'1pct_lift_n': 97, '2pct_lift_n': 25, '5pct_lift_n': 5}; reproduced n formula: {'1': 96, '2': 24, '5': 4} (within 1 of parent rounding).

## 4. Empirical Dec-2026 real-ask leg variance panel

- Panel: 29,546 resolved tickers, 20 ET dates (2026-12-03 00:00:00..2026-12-25 00:00:00), 1477.3/day; mean fee-adjusted ROI -0.1366, SD 1.892, date ICC 0.0006, game ICC 0.0595.

| cell | n | dates | per day | mean ROI | SD ROI | ICC_date | ICC_game | Brier_mid SD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| overall | 29,546 | 20 | 1477.3 | -0.1366 | 1.892 | 0.001 | 0.059 | 0.222 |
| NBA|0.05-0.20 | 5,283 | 17 | 310.8 | -0.1714 | 2.422 | 0.001 | 0.010 | 0.239 |
| NBA|0.20-0.50 | 3,265 | 17 | 192.1 | -0.1310 | 1.479 | 0.001 | 0.014 | 0.199 |
| NBA|0.50-0.80 | 2,133 | 17 | 125.5 | -0.0194 | 0.590 | 0.003 | 0.005 | 0.198 |
| NBA|0.80-1.00 | 2,889 | 17 | 169.9 | -0.0202 | 0.376 | 0.003 | 0.008 | 0.239 |
| NBA|<0.05 | 551 | 17 | 32.4 | -0.3315 | 3.473 | 0.000 | 0.093 | 0.174 |
| NCAAB|0.05-0.20 | 4,457 | 19 | 234.6 | -0.1946 | 2.495 | 0.011 | 0.200 | 0.235 |
| NCAAB|0.20-0.50 | 1,996 | 19 | 105.0 | -0.1450 | 1.390 | 0.010 | 0.310 | 0.180 |
| NCAAB|0.50-0.80 | 2,117 | 19 | 111.4 | -0.0277 | 0.674 | 0.008 | 0.444 | 0.171 |
| NCAAB|0.80-1.00 | 3,117 | 19 | 164.1 | -0.0281 | 0.340 | 0.007 | 0.488 | 0.232 |
| NCAAB|<0.05 | 1,617 | 19 | 85.1 | -0.4816 | 3.274 | 0.015 | 0.212 | 0.148 |
| NHL|0.05-0.20 | 1,322 | 14 | 94.4 | -0.2080 | 2.404 | 0.001 | 0.054 | 0.233 |
| NHL|0.20-0.50 | 746 | 14 | 53.3 | -0.0766 | 1.471 | 0.005 | 0.111 | 0.196 |
| NHL|0.50-0.80 | 41 | 13 | 3.1 | 0.0236 | 0.551 | 0.000 | 0.000 | 0.187 |

- Real-ask baseline ROI is negative in every cell (taker fee + spread); single-bet ROI SD is large (0.3-3.5 across price bands), so small ROI effects need large n unless paired/within-ticket designs are used.

## 5. Current quote and fill rates

- Quote snapshot cadence: 563 files, median gap **30.0 min**, p90 **40.0 min**, mean 63.5 min.
- RFQ fills (SLQ-086 parent): 450 fill tickets over 59 days = 7.63/day; small 2-8 leg fills 24 = **0.407/day**; matched <=30 min: 3 = **0.125/day**; matched <=10 min primary: **0**.
- Live RFQ sample (SLQ-085): 40 RFQs on one ET date, 15 makers, 206 quotes.
- Dec-2026 real-ask leg panel: 29,546 resolved legs over 20 ET dates = 1477.3/day (quote+result availability, not fills).

## 6. Monte Carlo power analysis

Power definition: one-sided detection P(t > t_.975) at 80% target, alpha=0.05 two-sided equivalent (95% CI lower bound > 0), clustered by ET date; exact taker fee; real asks; spread<=0.05. `dates` below are required ET dates at the stated current rate. Holm G=12 columns apply worst-case family-wise correction.

### 6.1 Single-leg real-ask ROI cells (required dates / bets)

| cell | +2% ROI dates (n) | +5% ROI dates (n) | +10% ROI dates (n) | +5% Holm12 dates (n) | per day |
|---|---:|---:|---:|---:|---:|
| overall | 90 (132,957) | 18 (26,591) | 15 (22,160) | 26 (38,410) | 1477.3 |
| NBA / 0.05-0.20 | 532 (165,324) | 93 (28,901) | 25 (7,769) | 149 (46,303) | 310.8 |
| NBA / 0.20-0.50 | 298 (57,234) | 49 (9,411) | 15 (2,881) | 77 (14,789) | 192.1 |
| NBA / 0.50-0.80 | 86 (10,790) | 15 (1,882) | 15 (1,882) | 22 (2,760) | 125.5 |
| NBA / 0.80-1.00 | 28 (4,758) | 15 (2,549) | 15 (2,549) | 15 (2,549) | 169.9 |
| NBA / <0.05 | 7304 (236,723) | 1169 (37,887) | 318 (10,306) | 2046 (66,311) | 32.4 |
| NCAAB / 0.05-0.20 | 2022 (474,321) | 325 (76,238) | 82 (19,236) | 525 (123,154) | 234.6 |
| NCAAB / 0.20-0.50 | 781 (82,044) | 127 (13,341) | 33 (3,467) | 202 (21,220) | 105.0 |
| NCAAB / 0.50-0.80 | 162 (18,050) | 27 (3,008) | 15 (1,671) | 42 (4,680) | 111.4 |
| NCAAB / 0.80-1.00 | 35 (5,742) | 15 (2,461) | 15 (2,461) | 15 (2,461) | 164.1 |
| NCAAB / <0.05 | 6015 (511,937) | 891 (75,833) | 223 (18,980) | 1560 (132,772) | 85.1 |
| NHL / 0.05-0.20 | 1348 (127,292) | 216 (20,397) | 60 (5,666) | 378 (35,695) | 94.4 |
| NHL / 0.20-0.50 | 1026 (54,676) | 180 (9,592) | 47 (2,505) | 288 (15,348) | 53.3 |
| NHL / 0.50-0.80 | 2045 (6,442) | 303 (954) | 84 (265) | 530 (1,670) | 3.1 |

### 6.2 RFQ multi-leg haircut h > 0 (30-min sensitivity variance, bracket=29+ bucket)

- sigma_ticket=0.2776, implied date ICC=0.6936; rates: matched <=30min **0.125/day**, qlog-era small fills **0.167/day**, historical small fills **0.407/day**. Primary <=10-min matched fills = 0 in 24 quote-log days, so primary-gate dates are not estimable until cadence is fixed.

| target h | n tickets (80% power) | sim power | Holm12 n | dates @0.125/day | dates @0.167/day | dates @0.407/day |
|---:|---:|---:|---:|---:|---:|---:|
| 0.02 | 1,513 | 0.816 | 2,648 | 12,104 | 9,078 | 3,720 |
| 0.05 | 242 | 0.802 | 424 | 1,936 | 1,452 | 595 |
| 0.1 | 64 | 0.800 | 106 | 512 | 384 | 158 |
| 0.25 | 12 | 0.810 | 17 | 96 | 72 | 30 |

### 6.3 Best-of-N paired RFQ lift (SLQ-085 variance, 40 RFQs/day peak)

| lift | ICC | dates required | RFQs required | sim power | Holm12 dates | dates @6 RFQs/day |
|---:|---:|---:|---:|---:|---:|---:|
| 1% | icc_0.00 | 14 | 560 | 1.000 | 14 | 94 |
| 1% | icc_0.10 | 14 | 560 | 0.812 | 21 | 94 |
| 1% | icc_0.25 | 30 | 1,200 | 0.845 | 45 | 200 |
| 1% | icc_0.50 | 54 | 2,160 | 0.837 | 86 | 360 |
| 2% | icc_0.00 | 14 | 560 | 1.000 | 14 | 94 |
| 2% | icc_0.10 | 14 | 560 | 1.000 | 14 | 94 |
| 2% | icc_0.25 | 14 | 560 | 0.974 | 14 | 94 |
| 2% | icc_0.50 | 16 | 640 | 0.847 | 22 | 107 |
| 5% | icc_0.00 | 14 | 560 | 1.000 | 14 | 94 |
| 5% | icc_0.10 | 14 | 560 | 1.000 | 14 | 94 |
| 5% | icc_0.25 | 14 | 560 | 1.000 | 14 | 94 |
| 5% | icc_0.50 | 14 | 560 | 1.000 | 14 | 94 |

### 6.4 Padding EV and E[logW] (SLQ-084 variance)

| target | EV dates (tickets) | sim power | Holm12 dates (tickets) |
|---:|---:|---:|---:|
| EV delta +0.05 | 332 (1,613) | 0.817 | 581 (2,822) |
| EV delta +0.1 | 83 (403) | 0.802 | 146 (709) |
| EV delta +0.2 | 24 (117) | 0.811 | 37 (180) |
| logW delta -0.003 | 54 (262) | 0.811 | — |
| logW delta -0.005 | 23 (112) | 0.835 | — |
| logW delta -0.007 | 15 (73) | 0.895 | — |

- Observed SLQ-084 EV delta mean 0.1019, date CI [-0.10008655030452704, 0.38144609587260975] (straddles 0 at 34 tickets/7 days). Observed logW delta -0.0071, date CI [-0.015142886444650738, -0.0035019355854930653] (already excludes 0 at 7 days, so padding harm on logW is detected; positive EV still needs the n above).


### 6.5 Maker ROI adverse-selection sensitivity (NO maker ROI claim)

- No maker-priced ROI/EDGE claim is made. FBQ-400 maker_fill_simulator.py and fbq404_work/shadow_sim.parquet are not present in this workspace snapshot; research/strategy_lab/shadow_quotes.db is 0 bytes. Maker ROI claims are forbidden without the fill-conditional simulation.
- FBQ-400 fill adverse-selection reference: -0.81pp to -2.19pp. To certify net +2pp maker ROI, gross edge must be 2.81% to 4.19%. Reference cell NBA|0.50-0.80 (sigma=0.590, ICC=0.003, 125.5/day):
  - gross +2.81%: 45 dates / 5,646 bets (sim power 0.841).
  - gross +4.19%: 21 dates / 2,635 bets (sim power 0.805).

### 6.6 Calibration Brier/log-loss planning

- Kalshi mid Brier mean 0.1272, SD 0.2222, date ICC 0.0007; paired-diff SD sensitivity rho=0.5/0.8.

| Brier improvement | rho | paired diff SD | n quotes | dates @1477/day |
|---:|---:|---:|---:|---:|
| 0.002 | 0.5 | 0.222 | 96,881 | 66 |
| 0.002 | 0.8 | 0.141 | 38,753 | 27 |
| 0.005 | 0.5 | 0.222 | 15,501 | 15 |
| 0.005 | 0.8 | 0.141 | 6,201 | 15 |
| 0.01 | 0.5 | 0.222 | 3,876 | 15 |
| 0.01 | 0.8 | 0.141 | 1,551 | 15 |

### 6.7 Multiplicity (BH/Holm)

- Holm n multiplier vs unadjusted by grid size G: {"1": 1.0, "4": 1.421, "12": 1.751, "24": 1.957}
- G=12 MC check: {"leg_roi_5pct_mid_cell": {"K_unadjusted": 15, "family_power_unadjusted": {"BH_family_power": 0.424, "Holm_family_power": 0.414}, "K_holm": 22, "family_power_holm_K": {"BH_family_power": 0.673, "Holm_family_power": 0.663}}, "padding_EV_0.10": {"K_unadjusted": 83, "K_holm": 146}}

## 7. Feature discovery (WF OOS, >=2 new candidate variables)

- Panel after box/DNP match: 14,100 NBA prop quotes (from 14,121; DNP/box-unmatched excluded 21). Split: 2026-12-03..2026-12-12 train, 2026-12-13..2026-12-26 test; zero game overlap **True**.

| candidate variable | source | train n (dates) | train slope | test n (dates) | test slope | test 95% CI (date-cluster) | p | q_BH | q_Holm | direction consistent | passes OOS EDGE |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---|
| player_rotation_minutes_sd_prev5 | nba_box_player_games.parquet | 5,551 (9) | -0.0314 | 8,297 (8) | 0.0126 | [-0.0172, 0.0424] | 0.3518 | 0.386 | 0.7035 | False | False |
| team_rest_days_diff | nba_games.parquet | 5,729 (9) | 0.0864 | 8,371 (8) | 0.0203 | [-0.0317, 0.0723] | 0.3860 | 0.386 | 0.7035 | True | False |

- OOS effect per 1 SD and required n at observed effect: player_rotation_minutes_sd_prev5: eff=0.02478, n_req=38916; team_rest_days_diff: eff=0.01592, n_req=93856.
- Feature discovery verdict: NO OOS EDGE; both candidates are proposed for forward logging (rotation volatility and rest-days differential), not for trading.

## 8. Forward logging spec (research doc only; no live wiring)

**Status:** RESEARCH DOC ONLY — no live wiring, no recorder edits, no orders/RFQs

**Objective:** Make the next RFQ run decisive: log every RFQ, quote, fill and settlement link with ET slate_date, game_id, sport, leg count, price band and exact fees; snapshot active RFQ tickers at <=5 min cadence so fill quotes satisfy the <=10 min primary gate.

**Cadence:**
- global_quote_snapshot: keep >=2 snapshots/hour (every 20-30 min) for full board coverage
- active_rfq_and_leg_tickers: every <=5 min from RFQ request through fill/settlement; capture exact pre-fill snapshot within <=5 min
- event_driven: log immediately on RFQ request, each quote create/update/delete, fill, settlement, and leg outcome change
- minimum_daily_quota: >=15 ET dates and >=50 resolved tickets per pre-registered cell before any EDGE test; never test on a single date

**Required fields:**
- event_identity: rfq_id, quote_id, maker_hashed_id (stable hash, no raw id), request_id/base_fingerprint, rfq_round_or_repeat_index, event_type (request|quote|update|delete|fill|settle), event_ts_utc, snapshot_age_sec
- timing_and_slate: game_start_utc, et_slate_date (America/New_York), game_id, sport, series, market_ticker, line, player_or_team, minutes_to_tip, time_to_fill_sec
- ticket_structure: combo_leg_count, combo_legs[] (market_ticker, side, outcome, leg_ask_yes/leg_ask_no, leg_bid_yes/leg_bid_no at request and at fill), price_band, same_game_share, legs_per_game_max, posted_mult, target_cost, contracts_fp
- pricing: no_bid_dollars_or_yes_px, yes_px_at_request, yes_px_at_quote, yes_px_at_fill, fill_price_p, implied_multiplier, spread_at_fill, real_ask_only_flag (translated_main_fair rows banned), fee_taker_ceil_7p1mp100, rfq_exit_fee_cos093a, h29_1_0854x_cut_flag
- outcome: settled_result (yes/no/void/scalar_dnp), settled_time_utc, won, dnp_excluded_flag, leg_outcomes[], p_model_pre_fill (optional diagnostic only), p_market_mid_pre_fill
- maker_sim_requirements: pre_fill_bid, pre_fill_ask, post_request_ask_path_until_fill, ask_crosses_bid_pretip_flag, min_ask_le_L_at_bid, bid_plus_1c_fill_flag, maker_fill_simulator_version; no maker ROI claim without running FBQ-400 fill-conditional simulation

**Pre-registered tests:**
- T1 haircut h(K)>0 by leg-count bucket (2-8 legs): 30-min sensitivity and <=10-min primary; ticket- and ET-date-clustered bootstrap; n>=14 ET dates and >=50 tickets per cell.
- T2 padded-vs-unpadded EV/$1 and E[logW] delta (SLQ-084): one-sided positive EV test, clustered by ticket, ET date, game; require n_days>=14.
- T3 best-of-N paired multiplier lift vs single random maker (N=2,3,5; SLQ-085): RFQ- and ET-date-clustered paired test; pre-register ICC sensitivity.
- T4 maker identity stability and rank-1 heterogeneity permutation test; leave-one-date-out and leave-one-base-out.
- T5 single-leg real-ask fee-adjusted ROI cells (sport x price band): exact taker fee, spread<=0.05, ET-date and game-clustered 95% CI lower>0; price-matched placebo mandatory.
- T6 calibration Brier/log-loss vs BOTH B1_market_close and Kalshi mid on paired forecasts; same bets/dates.
- Multiplicity: BH AND Holm across the full grid; EDGE requires both clusterings CI>0, Holm q<=0.05, n>=50 bets, >=15 ET dates, fee survival, no synthetic zero-vig rows, maker claims gated by FBQ-400 sim.

**Sample-size targets extracted from power analysis:**
```json
{
 "leg_ask_roi_plus5pct_mid_price_cell": {
  "K_dates_required": 15,
  "n_bets_required": 1882,
  "sim_power_at_K": 0.8253,
  "min_dates_gate_ok": true,
  "min_n_gate_ok": true,
  "holm_G12_K_dates": 22,
  "holm_G12_n_bets": 2760,
  "holm_G12_sim_power": 0.6833,
  "dates_at_current_rate": 15
 },
 "leg_ask_roi_plus5pct_overall": {
  "K_dates_required": 18,
  "n_bets_required": 26591,
  "sim_power_at_K": 0.844,
  "min_dates_gate_ok": true,
  "min_n_gate_ok": true,
  "holm_G12_K_dates": 26,
  "holm_G12_n_bets": 38410,
  "holm_G12_sim_power": 0.7173,
  "dates_at_current_rate": 18
 },
 "haircut_0.10_30min": {
  "n_tickets_required": 64,
  "sim_power_at_n": 0.8,
  "n_tickets_holm_G12": 106,
  "dates_required": {
   "qlog_small_fill_rate_0.167": 384,
   "matched_30min_rate_0.125": 512,
   "small_fill_historical_0.407": 158
  }
 },
 "haircut_0.02_30min": {
  "n_tickets_required": 1513,
  "sim_power_at_n": 0.816,
  "n_tickets_holm_G12": 2648,
  "dates_required": {
   "qlog_small_fill_rate_0.167": 9078,
   "matched_30min_rate_0.125": 12104,
   "small_fill_historical_0.407": 3720
  }
 },
 "order_stat_best3_1pct_lift_icc0": {
  "K_dates_required": 14,
  "n_rfqs_required": 560,
  "sim_power_at_K": 1.0,
  "holm_G12_K_dates": 14,
  "holm_G12_n_rfqs": 560,
  "dates_at_40_per_day": 14,
  "dates_at_6_per_day": 94
 },
 "order_stat_best3_1pct_lift_icc0.25": {
  "K_dates_required": 30,
  "n_rfqs_required": 1200,
  "sim_power_at_K": 0.8447,
  "holm_G12_K_dates": 45,
  "holm_G12_n_rfqs": 1800,
  "dates_at_40_per_day": 30,
  "dates_at_6_per_day": 200
 },
 "padding_ev_0.10": {
  "K_dates_required": 83,
  "n_tickets_required": 403,
  "sim_power_at_K": 0.802,
  "holm_G12_dates": 146,
  "holm_G12_tickets": 709
 },
 "padding_ev_0.20": {
  "K_dates_required": 24,
  "n_tickets_required": 117,
  "sim_power_at_K": 0.8107,
  "holm_G12_dates": 37,
  "holm_G12_tickets": 180
 },
 "calibration_brier_0.005_rho0.5": {
  "sd_paired_diff": 0.2222,
  "n_quotes_required": 15501,
  "K_dates_required": 15
 }
}
```

**Stop rules:**
- Do not run an EDGE test until the cell has >=15 ET dates and >=50 resolved, fee-paid tickets/quotes; report TOO SHORT inside the JSON rather than re-running.
- If pre-registered test power is <0.80 at achievable horizon, report INCONCLUSIVE/TOO SHORT and do not claim an edge.
- Any maker-priced claim is blocked until maker_fill_simulator.py runs on fill-conditional shadow data; raw shadow_quotes.db is 0 bytes/offloaded.
- Ban translated_main_fair rows from all ROI/EDGE claims; gate real-vig consensus_main or real Kalshi asks separately.

## 9. Dates needed at current fill rate — bottom line

- **Small 2-8 leg haircut:** detecting h=0.02 needs 1,513 matched tickets = 12,104 ET dates at 0.125 matched fills/day (or 3,720 dates at 0.407/day). Detecting a large h=0.25 needs 12 tickets = 96 dates at 0.125/day, 30 at 0.407/day.
- **Padding EV:** detecting +0.10 EV/$1 needs 83 ET dates (403 tickets) at current 4.86 padded tickets/day; +0.20 needs 24 dates (117 tickets). logW harm is already detected at 34 tickets/7 days.
- **Order-stat best-of-3:** SLQ-085 analytic cell target is 97 RFQs for 1% lift at ICC=0; the >=14-ET-date gate raises this to 560 RFQs (14 dates at 40 RFQs/day). At ICC=0.25 the requirement rises to 1,200 RFQs / 30 dates (40 RFQs/day).
- **Single-leg real-ask ROI:** +5% ROI needs 26,591 bets / 18 ET dates overall; mid-price NBA 0.50-0.80 needs 1,882 bets / 15 dates. +2% overall needs 132,957 bets / 90 dates.
- **Conclusion:** current quote cadence (~30 min) and small-fill rate (~0.125-0.41/day) cannot decisively test small RFQ effects in reasonable time. The spec enforces <=5 min active ticker snapshots, event-driven RFQ/quote/fill logging, ET slate-date joins, exact fees, and pre-registered stop rules; it does not create an edge.

## 10. Artifacts and guardrails

- Script: `research/freebuff_runs/fbq852_strat_rfq_power_analysis_forward_logging_spec.py`
- Metrics: `research/freebuff_runs/fbq852_strat_rfq_power_analysis_forward_logging_spec.json`
- Report: `research/freebuff_runs/fbq852_strat_rfq_power_analysis_forward_logging_spec.md`
- OOS predictions CSV: none (Not generated: this study has no predictive strategy model and makes no EDGE claim; DEPLOYABLE FIX is a logging/process fix only.)
- No intermediate raw prediction dumps created; only compact JSON/MD/script remain. No existing git-tracked study report overwritten. No git commit/push. MASTER_FINDINGS.md appended with a 5-line summary.
