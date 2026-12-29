# FBQ-481: 1c-Spread Passive-Bid Time-to-Tip Microstructure (Early Sharp Steam vs Late Retail Flow)

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **EDGE detail:** pooled OOS WF 1c passive-bid fill ROI=-4.54% gid CI=[-6.7%, -2.3%] date CI=[-6.3%, -2.7%]; n_days=16 n_fills=10458; ROI>0 both clusters=False; power=True; q_BH<=0.05=True (q=0.0021780303030303027); beats Early=False; beats taker B1=False; LODO survives=False
- **DEPLOYABLE FIX detail:** quote Late-Early Delta_AS=+29.71% (gid CI [+13.75pp, +46.62pp], date CI [+25.10pp, +34.45pp]); quote q_BH<=0.05=True; shadow_sim Early-vs-Late status=not_estimable (shadow Early n=1, fills=0); shadow reduction pass=False
- **Multiplicity (<=24 pre-registered):** tests=24 (with p=23); BH<=0.05=12; Holm<=0.05=12
- **F3 coverage:** quote_time_log rows=2,923,016, unique legs=65,079, games=1,073, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); matched settled rows=1,315,626, tickers=30,239, ET dates=19; results.jsonl rows=30,799, settled=30,423, dates=22; Nov 28-29 excluded (quote rows=0, results dates=0).
- **Guardrails:** real Kalshi bid/ask only; translated_main_fair rows=0; spread<=0.05; exact maker/taker ceil fees; DNP/void excluded=376; ET slate_date from game_start_utc; maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet (cache rows=9,989, 1c rows=5,320, dates=10); odds_hist.db read-only ?mode=ro (rows_used=689,912, Dec-2026 rows=0).

## 1. Data, Split & Structural Coverage
- Panel dates (17): 2026-12-03, 2026-12-04, 2026-12-05, 2026-12-06, 2026-12-07, 2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23
- Train (first 60%, 11 dates): 2026-12-03, 2026-12-04, 2026-12-05, 2026-12-06, 2026-12-07, 2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13
- Holdout OOS (last 40%, 6 dates): 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23
- Expanding WF OOS (16 dates): 2026-12-04, 2026-12-05, 2026-12-06, 2026-12-07, 2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23
- Panel build audit: {"rows_settled": 1315626, "rows_valid": 414486, "rows_valid_1c": 196544, "rows_valid_1c_nov_excl": 0, "rows_no_future_snapshot": 56254, "nfl_rows_in_panel": 0, "nfl_rows_with_future_snapshot": 0, "entries_all_sports": 107730, "entries_primary_sports": 107730, "entries_excluded_nfl": 0, "entries_excluded_not_1c": 57828, "entries_1c": 49902}
- NFL audit: quote tickers=1,725, matched settled tickers=0; NFL excluded from primary pool.
- Late-window snapshot structure: {"late_snapshot_rows_all_spreads": 55332, "late_rows_with_future_snapshot": 680, "late_dates_with_future_snapshot": 3, "late_dates_with_future_list": ["2026-12-05", "2026-12-08", "2026-12-12"], "last_snapshot_mtt_median": 20.99}
- Structural note: quote_time_log snapshots are ~30 min apart and the final pregame snapshot is typically T-21.0m; the last snapshot has no later pregame snapshot. Thus Late (T-45..T-5m) entries with an observable future ask exist only on 3 dates (2026-12-05, 2026-12-08, 2026-12-12).

## 2. Causal Book Anchor (`data/odds_hist.db`, URI `?mode=ro`)
- Rows used=689,912; max snapshot=2026-10-21T01:00:36Z; max commence=2026-10-21T01:10:00Z; Dec-2026 rows=0; NCAAB rows=0; direct Dec-2026 joinable=False.
- All odds_hist rows end 2026-10-21 and there are zero Dec-2026 rows and zero NCAAB rows, so no row-level Dec-2026 book join exists. Historical book overround is used only as a causal (strictly pre-Dec-2026) vig anchor/benchmark.

| sport | n_rows | median_overround | mean_overround |
|---|---|---|---|
| americanfootball_nfl | 144,692 | 6.78% | 6.72% |
| basketball_nba | 480,392 | 6.80% | 6.87% |
| icehockey_nhl | 64,828 | 6.54% | 6.86% |

| sport | market | n_rows | n_events | median_overround | p25 | p75 | median_devig_over |
|---|---|---|---|---|---|---|---|
| americanfootball_nfl | player_reception_yds | 63,984 | 280 | 6.93% | 6.49% | 6.98% | 0.500 |
| americanfootball_nfl | player_receptions | 57,351 | 280 | 6.71% | 6.34% | 7.11% | 0.488 |
| americanfootball_nfl | player_rush_yds | 23,357 | 268 | 6.93% | 6.51% | 6.98% | 0.500 |
| basketball_nba | player_assists | 91,091 | 948 | 6.83% | 6.44% | 7.30% | 0.490 |
| basketball_nba | player_points | 147,187 | 961 | 6.80% | 6.41% | 7.45% | 0.500 |
| basketball_nba | player_rebounds | 124,261 | 948 | 6.80% | 6.39% | 7.26% | 0.490 |
| basketball_nba | player_threes | 117,853 | 960 | 6.78% | 6.37% | 7.26% | 0.480 |
| icehockey_nhl | player_points | 23,032 | 357 | 6.49% | 6.30% | 6.97% | 0.455 |
| icehockey_nhl | player_shots_on_goal | 41,796 | 365 | 6.57% | 6.41% | 7.18% | 0.509 |

## 3. Primary Window Cells (quote_time_log, 1c-spread passive bid)
- Entry windows: Early=(120,240]m nearest 180; Mid=(45,120]m nearest 82.5; Late=(5,45]m nearest 25. Passive fill = future_min_ask <= bid; raw bid+1c touch = future_min_ask <= bid+1c (at 1c spread this is the ask = taker B1).
### Full panel
| window | n | n_fills | fill_rate | y_fill | AS_vs_all | AS_vs_unfilled | ROI_fill | gid 95%CI | date 95%CI | n_days |
|---|---|---|---|---|---|---|---|---|---|---|
| early | 23688 | 6412 | 27.1% | 0.468 | -3.24pp | -4.45pp | -3.77% | [-6.1%, -1.4%] | [-5.6%, -2.0%] | 17 |
| mid | 25954 | 4343 | 16.7% | 0.451 | -4.87pp | -5.85pp | -5.51% | [-8.4%, -2.6%] | [-8.3%, -2.4%] | 17 |
| late | 260 | 21 | 8.1% | 0.762 | +26.19pp | +28.49pp | +30.93% | [-2.3%, +76.0%] | [+24.0%, +38.6%] | 3 |
| pooled | 49902 | 10776 | 21.6% | 0.462 | -3.84pp | -4.90pp | -4.38% | [-6.6%, -2.1%] | [-6.2%, -2.5%] | 17 |

### WF OOS (16 dates)
| window | n | n_fills | fill_rate | y_fill | AS_vs_all | AS_vs_unfilled | ROI_fill | gid 95%CI | date 95%CI | n_days |
|---|---|---|---|---|---|---|---|---|---|---|
| early | 22728 | 6207 | 27.3% | 0.465 | -3.52pp | -4.84pp | -3.98% | [-6.4%, -1.5%] | [-5.8%, -2.3%] | 16 |
| mid | 25070 | 4230 | 16.9% | 0.450 | -4.96pp | -5.97pp | -5.59% | [-8.6%, -2.6%] | [-8.6%, -2.5%] | 16 |
| late | 260 | 21 | 8.1% | 0.762 | +26.19pp | +28.49pp | +30.93% | [-3.1%, +76.2%] | [+24.0%, +38.6%] | 3 |
| pooled | 48058 | 10458 | 21.8% | 0.460 | -4.04pp | -5.17pp | -4.54% | [-6.6%, -2.3%] | [-6.3%, -2.7%] | 16 |

### Holdout OOS (6 dates)
| window | n | n_fills | fill_rate | y_fill | AS_vs_all | AS_vs_unfilled | ROI_fill | gid 95%CI | date 95%CI | n_days |
|---|---|---|---|---|---|---|---|---|---|---|
| early | 10190 | 2785 | 27.3% | 0.452 | -4.76pp | -6.55pp | -4.55% | [-7.8%, -1.5%] | [-7.2%, -2.2%] | 6 |
| mid | 10712 | 1766 | 16.5% | 0.437 | -6.29pp | -7.53pp | -7.72% | [-12.0%, -3.7%] | [-11.6%, -3.9%] | 6 |
| late | 0 | 0 | - | - | - | - | - | - | - | - |
| pooled | 20902 | 4551 | 21.8% | 0.446 | -5.35pp | -6.84pp | -5.78% | [-8.7%, -2.8%] | [-7.4%, -4.0%] | 6 |

### Train (11 dates)
| window | n | n_fills | fill_rate | y_fill | AS_vs_all | AS_vs_unfilled | ROI_fill | gid 95%CI | date 95%CI | n_days |
|---|---|---|---|---|---|---|---|---|---|---|
| early | 13498 | 3627 | 26.9% | 0.479 | -2.08pp | -2.85pp | -3.19% | [-6.4%, -0.1%] | [-5.4%, -0.8%] | 11 |
| mid | 15242 | 2577 | 16.9% | 0.461 | -3.90pp | -4.69pp | -4.01% | [-8.0%, -0.1%] | [-7.9%, +0.6%] | 11 |
| late | 260 | 21 | 8.1% | 0.762 | +26.19pp | +28.49pp | +30.93% | [-2.8%, +77.6%] | [+24.0%, +38.6%] | 3 |
| pooled | 29000 | 6225 | 21.5% | 0.473 | -2.74pp | -3.49pp | -3.39% | [-6.2%, -0.2%] | [-6.0%, -0.8%] | 11 |

- Taker B1 OOS WF ROI: -3.90%; raw bid+1c touch fill rate=0.892 (fills=42861).

## 4. Stratified WF OOS Decomposition
### Sport
| bucket | n | n_fills | n_days | AS_vs_all | ROI_fill | gid 95%CI | date 95%CI |
|---|---|---|---|---|---|---|---|
| NCAAB | 12526 | 2686 | 16 | +0.82pp | -1.01% | [-5.8%, +4.0%] | [-6.4%, +2.8%] |
| NBA | 31796 | 7184 | 15 | -5.89pp | -6.43% | [-9.0%, -3.9%] | [-9.8%, -3.8%] |
| NHL | 3736 | 588 | 13 | -3.74pp | +1.21% | [-6.9%, +8.8%] | [-7.4%, +11.6%] |

### Liquidity tier
| bucket | n | n_fills | n_days | AS_vs_all | ROI_fill | gid 95%CI | date 95%CI |
|---|---|---|---|---|---|---|---|
| game_line | 12526 | 2686 | 16 | +0.82pp | -1.01% | [-5.8%, +3.7%] | [-6.4%, +2.6%] |
| prop | 35532 | 7772 | 16 | -5.73pp | -5.87% | [-8.4%, -3.4%] | [-8.8%, -3.2%] |

### Price band
| bucket | n | n_fills | n_days | AS_vs_all | ROI_fill | gid 95%CI | date 95%CI |
|---|---|---|---|---|---|---|---|
| 35_65 | 5016 | 1432 | 16 | -1.82pp | -4.47% | [-11.2%, +2.0%] | [-11.0%, +0.7%] |
| 65_85 | 12176 | 2674 | 16 | -2.03pp | -2.18% | [-4.9%, +0.6%] | [-5.1%, +0.7%] |
| lt35 | 21521 | 4922 | 16 | -0.22pp | -15.57% | [-21.9%, -8.2%] | [-21.3%, -8.1%] |
| gt85 | 9345 | 1430 | 16 | -0.79pp | +0.05% | [-2.1%, +2.1%] | [-1.9%, +1.7%] |
| outside_35_65 | 43042 | 9026 | 16 | -4.40pp | -4.55% | [-6.6%, -2.3%] | [-6.6%, -2.2%] |

## 5. Pre-registered Tests (<=24 family, BH/Holm)
| test | dataset | metric | n | n_fills | n_days | point | gid 95%CI | date 95%CI | p | q_BH | q_Holm | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PRIMARY_POOLED_ROI | quote_time_log_wf_oos | roi_fill | 48058 | 10458 | 16 | -4.54% | [-6.7%, -2.3%] | [-6.3%, -2.7%] | 0.0010 | 0.0022 | 0.0230 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| EARLY_ROI | quote_time_log_wf_oos | roi_fill | 22728 | 6207 | 16 | -3.98% | [-6.4%, -1.6%] | [-5.9%, -2.2%] | 0.0010 | 0.0022 | 0.0230 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| MID_ROI | quote_time_log_wf_oos | roi_fill | 25070 | 4230 | 16 | -5.59% | [-8.5%, -2.5%] | [-8.5%, -2.2%] | 0.0010 | 0.0022 | 0.0230 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| LATE_ROI | quote_time_log_wf_oos | roi_fill | 260 | 21 | 3 | +30.93% | [-4.4%, +80.4%] | [+24.0%, +38.6%] | 0.0010 | 0.0022 | 0.0230 | LT_14_DAYS,LT_150_FILLS,CI_GID_SPANS_ZERO |
| TAKER_B1_ROI | quote_time_log_wf_oos | roi_taker | 48058 | 10458 | 16 | -3.90% | [-3.9%, -3.9%] | [-3.9%, -3.9%] | 0.0010 | 0.0022 | 0.0230 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| LATE_MINUS_EARLY_AS_QUOTE | quote_time_log_wf_oos | delta_as | 22988 | 6228 | 16 | +29.71pp | [+13.75pp, +46.62pp] | [+25.10pp, +34.45pp] | 0.0010 | 0.0022 | 0.0230 | STRUCTURAL_LATE_SPARSE |
| SHADOW_LATE_ROI | shadow_sim_1c_late | roi_fill | 5175 | 980 | 10 | +1.63% | [-4.4%, +7.3%] | [-3.5%, +6.1%] | 0.5137 | 0.6279 | 0.0360 | N_DAYS_10_LT_14,LT_14_DAYS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| SHADOW_LATE_AS | shadow_sim_1c_late | as_all | 5175 | 980 | 10 | +2.60pp | [-1.33pp, +6.32pp] | [-0.82pp, +5.69pp] | 0.1429 | 0.2348 | 1.0000 | N_DAYS_10_LT_14,LT_14_DAYS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| SHADOW_LATE_MINUS_EARLY_AS | shadow_sim_1c | delta_as | 0 | 0 | 0 | - | - | - | - | - | - | STRUCTURAL_SHADOW_NO_EARLY,NOT_ESTIMABLE |
| EARLY_AS | quote_time_log_wf_oos | as_all | 22728 | 6207 | 16 | -3.52pp | [-4.94pp, -2.09pp] | [-4.86pp, -1.92pp] | 0.0010 | 0.0022 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| MID_AS | quote_time_log_wf_oos | as_all | 25070 | 4230 | 16 | -4.96pp | [-6.72pp, -3.13pp] | [-7.00pp, -2.55pp] | 0.0010 | 0.0022 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| LATE_AS | quote_time_log_wf_oos | as_all | 260 | 21 | 3 | +26.19pp | [+10.87pp, +43.33pp] | [+22.73pp, +30.00pp] | 0.0010 | 0.0022 | 0.0230 | LT_14_DAYS,LT_150_FILLS |
| SPORT_NCAAB_ROI | quote_time_log_wf_oos | roi_fill | 12526 | 2686 | 16 | -1.01% | [-5.8%, +4.0%] | [-6.4%, +2.8%] | 0.6707 | 0.7011 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| SPORT_NBA_ROI | quote_time_log_wf_oos | roi_fill | 31796 | 7184 | 15 | -6.43% | [-9.0%, -3.9%] | [-9.8%, -3.8%] | 0.0010 | 0.0022 | 0.0230 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| SPORT_NHL_ROI | quote_time_log_wf_oos | roi_fill | 3736 | 588 | 13 | +1.21% | [-6.9%, +8.8%] | [-7.4%, +11.6%] | 0.8406 | 0.8406 | 1.0000 | LT_14_DAYS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| TIER_GAME_LINE_ROI | quote_time_log_wf_oos | roi_fill | 12526 | 2686 | 16 | -1.01% | [-5.8%, +3.7%] | [-6.4%, +2.6%] | 0.6187 | 0.7011 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| TIER_PROP_ROI | quote_time_log_wf_oos | roi_fill | 35532 | 7772 | 16 | -5.87% | [-8.4%, -3.4%] | [-8.8%, -3.2%] | 0.0010 | 0.0022 | 0.0230 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| BAND_35_65_ROI | quote_time_log_wf_oos | roi_fill | 5016 | 1432 | 16 | -4.47% | [-11.2%, +2.0%] | [-11.0%, +0.7%] | 0.0990 | 0.1751 | 0.0230 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| BAND_OUTSIDE_35_65_ROI | quote_time_log_wf_oos | roi_fill | 43042 | 9026 | 16 | -4.55% | [-6.6%, -2.3%] | [-6.6%, -2.2%] | 0.0030 | 0.0057 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| FEAT_OBI_SIDE | quote_time_log_wf_oos | delta_roi | 48058 | 10458 | 16 | +2.49% | [-2.0%, +7.1%] | [-1.6%, +6.8%] | 0.2369 | 0.3405 | 0.0230 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| FEAT_MODEL_DIV | quote_time_log_wf_oos | delta_roi | 42142 | 8900 | 16 | -4.40% | [-10.0%, +1.0%] | [-9.6%, +2.3%] | 0.1939 | 0.2973 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| FEAT_CADENCE_PH | quote_time_log_wf_oos | delta_roi | 47044 | 10227 | 16 | +1.40% | [-2.7%, +5.6%] | [-2.7%, +5.5%] | 0.5187 | 0.6279 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| FEAT_MID_MOM_C | quote_time_log_wf_oos | delta_roi | 47044 | 10227 | 16 | -2.23% | [-6.9%, +2.3%] | [-6.7%, +2.3%] | 0.3258 | 0.4408 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| FEAT_LOG_VOLUME | quote_time_log_wf_oos | delta_roi | 48058 | 10458 | 16 | +0.78% | [-3.2%, +4.6%] | [-2.3%, +4.4%] | 0.6407 | 0.7011 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |

## 6. t2735u Microstructure Features (expanding-WF OOS, prior-date median threshold)
| feature | coverage | n_wf | fills_hi | fills_lo | ROI_hi | ROI_lo | OOS delta ROI (hi-lo) | date 95%CI |
|---|---|---|---|---|---|---|---|---|
| obi_side | 100.0% | 48058 | 3509 | 6949 | -2.96% | -5.45% | +2.49% | [-1.6%, +6.8%] |
| model_div | 87.7% | 42142 | 4622 | 4278 | -7.20% | -2.80% | -4.40% | [-9.6%, +2.3%] |
| cadence_ph | 97.9% | 47044 | 5267 | 4960 | -4.13% | -5.53% | +1.40% | [-2.7%, +5.5%] |
| mid_mom_c | 97.9% | 47044 | 2034 | 8193 | -6.61% | -4.38% | -2.23% | [-6.7%, +2.3%] |
| log_volume | 100.0% | 48058 | 5732 | 4726 | -4.19% | -4.97% | +0.78% | [-2.3%, +4.4%] |

- Feature definitions are causal at the entry snapshot: `obi_side` side-adjusted (yes_bid_size-yes_ask_size)/(sum) (signed by side); `model_div` = model_p_side - Kalshi mid (served model/book-shadow probability vs Kalshi); `cadence_ph` = 60/minutes since prior snapshot; `mid_mom_c` = signed mid change since prior snapshot in cents; `log_volume` = log1p(volume).

## 7. Guardrail-3 Maker Simulation (`maker_fill_simulator.py` on `shadow_sim.parquet`)
- shadow_sim cache rows=9,989, 1c-spread rows=5,320, dates=10 (2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21); window coverage={"late": 5175, "mid": 129, "out_of_range": 15, "early": 1}; Early n=1 (fills=0), Mid n=129 (fills=39), Late n=5175 (fills=980).
- raw shadow_quotes.db was offloaded by Backup Bot (absent); maker_fill_simulator.py standardize_shadow_cache + cell_stats run on fbq404_work/shadow_sim.parquet. Entries are concentrated at T-15..30m (Late), so Early-vs-Late is not estimable on shadow_sim (n_early=1).
| cell | n | n_fill | fill_rate | y_fill | AS_vs_all | AS_vs_unfilled | ROI_fill(maker ceil) | gid 95%CI | date 95%CI |
|---|---|---|---|---|---|---|---|---|---|
| all_1c_bid | 5320 | 1025 | 19.3% | 0.531 | +2.66pp | +3.29pp | +1.29% | [-4.4%, +6.7%] | [-3.9%, +5.9%] |
| late_1c_bid | 5175 | 980 | 18.9% | 0.530 | +2.60pp | +3.21pp | +1.63% | [-4.3%, +7.4%] | [-3.4%, +6.1%] |
| late_1c_raw_touch | 5175 | 5077 | 98.1% | 0.504 | +0.01pp | +0.36pp | -2.70% | [-3.0%, -2.4%] | [-3.0%, -2.4%] |
| mid_1c_bid | 129 | 39 | 30.2% | 0.564 | +5.25pp | +7.52pp | -4.97% | [-20.7%, +14.0%] | [-24.2%, +14.1%] |
| late_oos_1c_bid | 1897 | 384 | 20.2% | 0.529 | +2.52pp | +3.16pp | +3.01% | [-7.0%, +11.9%] | [-7.9%, +11.5%] |

- Shadow Posting split: first 60% dates train -> last 40% OOS; `late_oos_1c_bid` uses last 4 dates.

## 8. LODO Jackknife
- quote_time_log WF OOS pooled passive-bid ROI LODO (exclude 1 date): min=-4.91%, median=-4.63%, max=-3.91%; date-CI lower>0 exclusions=0/16; min CI lower=-6.63%; top2 excluded=['2026-12-08', '2026-12-11'] ROI=-5.07% CI=[-6.8%, -3.5%].
- shadow_sim Late 1c maker LODO (exclude 1 date): min=+0.37%, median=+1.62%, max=+3.20%; date-CI lower>0 exclusions=0/10.

## 9. Frozen Evaluator / Blind Recompute
- frozen_evaluator: {"preds_rows": 10458, "variant": "FBQ481_POOLED_1C_PASSIVE_OOS", "metrics": {"n": 10458, "n_priced": 10458, "hit_rate": 0.4595525, "roi_pre_fee": -0.02513829, "roi_post_fee": -0.04538873, "roi_one_contract_post_fee": -0.04538873, "p_value_roi_post_fee_le0": 1.0, "brier_model": 0.28681115, "brier_market": 0.15642831, "brier_skill_vs_market": -0.83349894}}
- blind_recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 10458, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-04 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 10458, "claimed": 10458.0, "units": "count", "recomputed": 10458, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.4595525, "claimed": 0.4595525, "units": "fraction", "recomputed": 0.4595525, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.04538873, "claimed": -0.04538873, "units": "fraction", "recomputed": -0.04538873, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3_wf_oos)"]}

## 10. Limitations & Verdict
- quote_time_log pre-tip snapshots are ~30 min apart; the final snapshot per ticker-side is typically T-21.0m and has no later pregame snapshot. Therefore Late (T-45..T-5m) entries with an observable future ask exist on only 3 ET dates (2026-12-05, 2026-12-08, 2026-12-12), 260 1c entries and 21 passive fills.
- shadow_sim.parquet (raw shadow_quotes.db offloaded) has entries concentrated at T-15..30m (Late) on 10 ET dates; Early has n=1, so Late-vs-Early is not estimable on shadow_sim. n_days=10 <14 gate.
- Both yes and no sides are pooled (maker_fill_simulator convention); y_all=0.5 exactly on balanced panels, so AS = y_fill - 0.5 for full-panel cells.
- odds_hist.db ends 2026-10-21 and has zero Dec-2026 and zero NCAAB rows; row-level Dec-2026 book join is impossible. Historical book overround is reported as a causal vig anchor only.
- Fixed 40% holdout has 6 ET dates (<14); gate n_days>=14 is evaluated on the 16-date expanding-window WF OOS series; both splits are reported.

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 11. Artifacts
- Script: `fbq481_slq048_c1_1c_spread_passive_bid_time_to_tip_multisport_microstructure.py`
- Metrics: `fbq481_slq048_c1_1c_spread_passive_bid_time_to_tip_multisport_microstructure.json`
- Report: `fbq481_slq048_c1_1c_spread_passive_bid_time_to_tip_multisport_microstructure.md`
- No raw prediction dumps retained (temp frozen-eval CSV deleted).
