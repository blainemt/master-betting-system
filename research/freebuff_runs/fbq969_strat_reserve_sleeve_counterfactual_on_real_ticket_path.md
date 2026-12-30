# FBQ-969 — Counterfactual: FBQ-946 reserve-sleeve and profit-only rollover on Blaine's actual settled ticket path

Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET dates from `America/New_York`; Dec-2026 cutoff `<= 2026-12-27`; Nov 28-29, 2026 excluded from all fits/evaluation; exact per-contract ceil taker fee `ceil(0.07*p*(1-p)*100 - 1e-12)/100` where a price/fee is computed; realized ticket stake is actual all-in cost. Zero `translated_main_fair` rows; no maker-ROI claim; no SQLite opened.
Generated: 2026-12-30T06:08:24.971508+00:00 | Preregistration: `research/freebuff_runs/fbq969_preregistration.json`

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: high against EDGE (negative real-ask F3 OOS ROI and no significant model beat vs Kalshi mid); moderate-high on the primary staking-process contrast (real settled ticket path, paired ET-date block bootstrap)
- **Strongest counterargument first:** the market already prices the signal, and fees plus spread exceed any remaining advantage, so every sizing rule on this ticket path is negative-EV; a protected reserve cannot create edge, it can only preserve capital and extend survival. Ticket selection is fixed to Blaine-selected long-shot combos (~4% win rate), so no ticket-selection edge is claimed.
- **Primary preregistered test:** reserve_sleeve_rollover vs realized_normalized on B0=$10.00: paired median log-wealth diff 0.3432 CI [-1.2674, 6.2146] (p=0.8500); paired median max-drawdown diff -0.2696 CI [-0.5000, 0.2506] (p=0.4560); block direction replication 2/3; primary pass = **False**.

## 1. Data audit and guardrails

- **Realized ticket path:** 665 unique realized tickets over 73 ET dates (2026-09-23..2026-12-29); total stake $1979.93, gross payout $1383.67, net P&L $-596.26, wins 28, median stake $1.50, close rows 19 (5 close-only cash-outs), B_needed $1104.06.
- **Source audit:** `data/real_kalshi_combos.jsonl` frozen slice lines=2606 of current 2676 lines (after-freeze appended lines excluded=70); settlement unique tickers 660, close unique tickers 19; close supersedes later settlement for overlapping tickers (no double count); fill-like rows 676 / 643 tickers; legs export 19098 rows / 613 tickets. Documented pre-bet p_model coverage: 339/665 tickets ({'none': 326, 'combo_log_fill': 271, 'legs_export_all_leg_model_prob': 68}); note-timestamp fallback tickets: ['KXMVECROSSCATEGORY0-S20262NREOIUOSE375F7U-LECWI7TSM', 'KXMVECROSSCATEGORY0-S2026XGW7VLLWM74CDGTD-IVPCDMOO5'].
- **Guardrails:** exact ceil taker fee on F3/consensus diagnostics; realized ticket stake is actual all-in cost; ET dates via `America/New_York`; Nov 28-29 excluded; zero `translated_main_fair`; no maker-ROI claim; no SQLite opened; no bets/RFQs/API calls/secrets; no tracked report overwritten.

## 2. Preregistered primary result and policy replay

- Primary starting bankroll B0=$10, B=2000 ET-date-block bootstrap (73 blocks), seed 20261229, common random numbers across policies; paired differences use per-bootstrap-sample log-wealth and max-drawdown differences.

| policy | median terminal log-wealth | median terminal $ | median max DD | P(total<0.01) | P(working<0.01) |
|---|---|---|---|---|---|
| realized_normalized | 1.3837 | 3.99 | 76.96% | 31.500% | 31.500% |
| reserve_sleeve_rollover | 1.6094 | 5.00 | 50.00% | 0.000% | 100.000% |
| daily_rollover | 2.3026 | 10.00 | 0.00% | 0.000% | 0.000% |
| flat_1 | -4.6052 | 0.00 | 100.00% | 82.800% | 82.800% |
| fixed_1_ladder | -4.6052 | 0.00 | 100.00% | 73.250% | 73.250% |
| reserve_sleeve_fixed_1_ladder | 1.6094 | 5.00 | 50.00% | 0.000% | 83.550% |
| kelly_1_4 | 2.3026 | 10.00 | 0.00% | 0.000% | 0.000% |
| reserve_sleeve_1_4 | 1.6094 | 5.00 | 50.00% | 0.000% | 61.550% |

| paired contrast | median log-wealth diff | 95% CI | p | median maxDD diff | 95% CI | p |
|---|---|---|---|---|---|---|
| reserve_sleeve_rollover_vs_realized_normalized | 0.3432 | [-1.2674, 6.2146] | 0.8500 | -0.2696 | [-0.5000, 0.2506] | 0.4560 |
| reserve_sleeve_rollover_vs_daily_rollover | -0.6931 | [-0.6931, 0.3987] | 0.0840 | 0.5000 | [0.5000, 0.5000] | 0.0010 |
| reserve_sleeve_1_4_vs_kelly_1_4 | -0.6931 | [-0.6931, -0.2747] | 0.0010 | 0.5000 | [0.2536, 0.5000] | 0.0010 |
| reserve_sleeve_fixed_1_ladder_vs_fixed_1_ladder | 6.2146 | [1.8086, 6.2146] | 0.0010 | -0.5000 | [-0.5214, -0.4334] | 0.0010 |
| reserve_sleeve_rollover_vs_flat_1 | 6.2146 | [1.7209, 6.9412] | 0.0020 | -0.5000 | [-0.5000, -0.4106] | 0.0010 |

- **Deterministic full-path replay (no bootstrap):**

| policy | terminal $ | log-wealth | max DD | ruin | working $ | reserve $ |
|---|---|---|---|---|---|---|
| realized_normalized | 4.60 | 1.5259 | 88.40% | False | 4.60 | 0.00 |
| reserve_sleeve_rollover | 5.00 | 1.6094 | 50.00% | False | 0.00 | 5.00 |
| daily_rollover | 10.00 | 2.3026 | 0.00% | False | 10.00 | 0.00 |
| flat_1 | 0.22 | -1.5059 | 97.78% | False | 0.22 | 0.00 |
| fixed_1_ladder | 0.22 | -1.5059 | 97.78% | False | 0.22 | 0.00 |
| reserve_sleeve_fixed_1_ladder | 5.22 | 1.6528 | 47.78% | False | 0.22 | 5.00 |
| kelly_1_4 | 10.00 | 2.3026 | 0.00% | False | 10.00 | 0.00 |
| reserve_sleeve_1_4 | 5.00 | 1.6094 | 50.00% | False | 0.00 | 5.00 |

| chronological block | dates | tickets | reserve logW | realized logW | d logW | reserve maxDD | realized maxDD | d maxDD | direction pass |
|---|---|---|---|---|---|---|---|---|---|
| 1 (2026-09-23..2026-10-29) | 25 | 84 | 1.6094 | -2.1902 | 3.7996 | 50.00% | 98.88% | -0.4888 | True |
| 2 (2026-10-30..2026-12-01) | 24 | 194 | 1.6094 | -2.5695 | 4.1790 | 50.00% | 99.23% | -0.4923 | True |
| 3 (2026-12-02..2026-12-29) | 24 | 387 | 1.6094 | 2.3812 | -0.7717 | 50.00% | 72.72% | -0.2272 | False |

| sensitivity | tickets | dates | logW diff median | 95% CI | maxDD diff median | 95% CI |
|---|---|---|---|---|---|---|
| b0_1104_06 | 665 | 73 | 0.5947 | [-1.1801, 10.9259] | -0.3177 | [-0.5000, 0.2317] |
| b0_100 | 665 | 73 | 0.5628 | [-1.2053, 8.5172] | -0.2957 | [-0.5000, 0.2493] |
| excl_close_only | 660 | 73 | 1.2474 | [-0.6661, 6.2146] | -0.3771 | [-0.5000, 0.1389] |
| excl_nov28_29 | 626 | 71 | 0.1998 | [-1.4016, 6.2146] | -0.2355 | [-0.5000, 0.2458] |

## 3. Dec-2026 F3 secondary execution check (real Kalshi asks, Design B folds)

- Panel `/workspace/master-betting/research/freebuff_runs/fbq880_work/f3_panel.parquet`: valid 60654 legs, 31651 tickers, 972 games, 22 ET dates (2026-12-03..2026-12-27); sports {'NBA': 31199, 'NCAAB': 24349, 'NHL': 5106}; mean ask 0.5304, hit 0.5208, mean fee 0.0144, ROI -8.77%.
- Coverage gate: quote_time_log files=628, rows=3666992, results rows=35508, matched tickers=31651; gate_15_dates=True, gate_23k_legs=True -> **PASS=True**. OOS Design B rows=48945, ET dates=18, games=738.

| cell | n | dates | games | ask | cost | hit | ROI cap-wt | ROI eq-wt | ROI date CI | ROI game CI | p_date | p_game | placebo ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all_legs | 48945 | 18 | 738 | 0.5311 | 0.5455 | 0.5215 | -4.40% | -8.64% | [-0.0456, -0.0424] | [-0.0448, -0.0432] | 0.0000 | 0.0000 | -2.65% |
| positive_edge | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA |
| top_decile_edge | 4895 | 17 | 623 | 0.8926 | 0.9026 | 0.8836 | -2.11% | -2.15% | [-0.0286, -0.0116] | [-0.0323, -0.0101] | 0.0003 | 0.0002 | -1.11% |

- **Calibration vs Kalshi mid:** Brier model 0.13324 vs mid 0.13325 (delta -0.000011, p_date 0.7030, p_game 0.4633); log-loss model 0.42618 vs mid 0.42619 (delta -0.000011, p_date 0.8415, p_game 0.5139); beats mid point=True, significant=False.
- B1_market_close: INCONCLUSIVE: historical real-vig consensus_main closes exist only through 2025-26 and Dec-2026 F3 has no full consensus_main baseline for these prop legs; Kalshi mid is the executable comparator here.
- Fold ROI: F1 n=19565 ROI -4.29%; F2 n=11415 ROI -4.68%; F3 n=17965 ROI -4.34%.
- Frozen evaluator: ran=True, rc=0, blind_rc=0, metrics={"n": 48945, "hit_rate": 0.5214832975789151, "brier": 0.13324131957251475, "log_loss": 0.4261832530809373, "brier_model": 0.13324131957251475, "brier_market": 0.133373472264787, "brier_skill_vs_market": 0.0009908469055216473, "ece_10bin": 0.006194257912489982, "roi_pre_fee": -0.018038786006013958, "roi_post_fee": -0.044014509825219164, "p_value_roi_post_fee_le0": 1.0}; result={"result": "PROMOTE_OK", "n_recomputed": 48945, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 48945, "claimed": 48945.0, "units": "count", "recomputed": 48945, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.5214832975789151, "claimed": 0.5214832975789151, "units": "fraction", "recomputed": 0.5214832975789151, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.13324131957251475, "claimed": 0.13324131957251475, "units": "fraction", "recomputed": 0.13324131957251475, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_market", "metric": "brier_market", "claimed_raw": 0.133373472264787, "claimed": 0.133373472264787, "units": "fraction", "recomputed": 0.133373472264787, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.4261832530809373, "claimed": 0.4261832530809373, "units": "fraction", "recomputed": 0.4261832530809373, "diff": 0.0, "status": "MATCH"}], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: test)"]}.

## 4. Historical real-vig consensus_main WF diagnostic

- Source `949971` rows; consensus_main only 146287 rows / 472 dates / 1284 games; seasons {'2024-25': 50028, '2023-24': 49163, '2025-26': 47096}; translated_main_fair used=0. Diagnostic closing-book prices, not executable Kalshi asks.
- 2024-25: n=50028, dates=161, games=435, Brier model 0.24472 vs B1 0.24478 (delta -0.000061, p_date 0.8164); logloss model 0.68235 vs B1 0.68249 (delta -0.000148, p_date 0.6565); diagnostic ROI eq-wt -10.05%.
- 2025-26: n=47096, dates=159, games=428, Brier model 0.24535 vs B1 0.24538 (delta -0.000028, p_date 0.9654); logloss model 0.68375 vs B1 0.68381 (delta -0.000056, p_date 0.9916); diagnostic ROI eq-wt -9.95%.

## 5. Mandatory autonomous feature discovery

- Candidates tested in strict chronological walk-forward OOS (all in BH/Holm ledger): F3 Design B 8, historical WF 5, local PBP NFL 6 (total 19). Historical prop-line feature tests use YES-side rows only (one side per line; opposite-side rows would cancel a direction-free coefficient).
- Local PBP NFL audit: matched rows 625 / matched unique legs 333 over dates 2026-10-29..2026-12-26 (PBP games 220). Folds: [{'fold': 1, 'train_start': '2026-09-01', 'train_end': '2026-11-30', 'test_start': '2026-12-01', 'test_end': '2026-12-21'}, {'fold': 2, 'train_start': '2026-09-01', 'train_end': '2026-12-23', 'test_start': '2026-12-24', 'test_end': '2026-12-26'}].
- Coverage limitation: local NBA PBP covers only 2026-12-20..26 and NHL PBP only 2026-03-28..29; MLB PBP only 2026-06-01..02, so those cannot be fit on Design B training folds; NFL PBP covers 2026-09-09..12-26 and is tested on 845 matched real NFL ticket legs using only prior-game information; Nov 28-29 excluded everywhere.

### F3 Design B

| candidate | n | dates | Brier delta | p_date | p_game | logloss delta | p_date | fold Brier deltas |
|---|---|---|---|---|---|---|---|---|
| pbox_minutes_volatility_prior5 | 27257 | 15 | 0.000001 | 0.0202 | 0.0000 | 0.000003 | 0.0195 | [0.0, 0.0, -0.0] |
| pbox_pts_trend_prior5 | 27257 | 15 | 0.000000 | 0.0672 | 0.0275 | 0.000000 | 0.5184 | [0.0, 0.0, -0.0] |
| pbox_stock_per_min_prior5 | 27257 | 15 | 0.000000 | 0.0002 | 0.0000 | 0.000000 | 0.1446 | [0.0, 0.0, 0.0] |
| team_b2b_flag | 28283 | 15 | 0.000000 | 0.4489 | 0.1821 | -0.000000 | 0.1644 | [0.0, -0.0, 0.0] |
| team_three_in_four_flag | 28283 | 15 | 0.000000 | 0.0137 | 0.0001 | -0.000000 | 0.8030 | [0.0, -0.0, 0.0] |
| mkt_log_volume | 48945 | 18 | 0.000000 | 0.1331 | 0.1360 | -0.000000 | 0.8451 | [0.0, -0.0, 0.0] |
| mkt_oi_to_volume | 48945 | 18 | 0.000000 | 0.0104 | 0.0568 | -0.000000 | 0.8378 | [0.0, -0.0, 0.0] |
| mkt_spread_over_mid | 48945 | 18 | 0.000023 | 0.4783 | 0.0224 | 0.000139 | 0.3144 | [5e-05, 1e-05, 0.0] |

### Historical WF

| candidate | n | dates | Brier delta | p_date | p_game | logloss delta | p_date | fold Brier deltas |
|---|---|---|---|---|---|---|---|---|
| prop_line_range_latest | 45717 | 320 | 0.000013 | 0.1094 | 0.1743 | 0.000026 | 0.1215 | [1e-05, 1e-05] |
| prop_best_over_minus_median | 45717 | 320 | -0.000010 | 0.1447 | 0.4238 | -0.000019 | 0.1551 | [-1e-05, -1e-05] |
| prop_line_drift | 45717 | 320 | 0.000391 | 0.0195 | 0.0068 | 0.001384 | 0.0089 | [0.00072, 4e-05] |
| prop_last_quote_hours_before | 45717 | 320 | 0.000027 | 0.0820 | 0.2041 | 0.000056 | 0.0816 | [5e-05, 0.0] |
| prop_fair_prob_dispersion | 42001 | 320 | 0.000010 | 0.1974 | 0.2872 | 0.000019 | 0.2376 | [2e-05, -0.0] |

### Local PBP NFL (real fill price)

| candidate | n | dates | Brier delta | p_date | p_game | logloss delta | p_date | fold Brier deltas |
|---|---|---|---|---|---|---|---|---|
| pbp_nfl_target_share_ewm3 | 462 | 7 | 0.000232 | 0.2617 | 0.1778 | 0.002608 | 0.2908 | [-0.00711, 0.00394] |
| pbp_nfl_air_yard_share_ewm3 | 462 | 7 | -0.001436 | 0.2575 | 0.1553 | -0.003093 | 0.2603 | [-0.00704, 0.0014] |
| pbp_nfl_red_zone_share_ewm3 | 462 | 7 | -0.000984 | 0.5896 | 0.7814 | -0.003076 | 0.6291 | [0.0005, -0.00174] |
| pbp_nfl_route_proxy_ewm3 | 462 | 7 | -0.000661 | 0.2601 | 0.1708 | -0.002413 | 0.2711 | [-0.00679, 0.00243] |
| pbp_nfl_team_pass_oe_ewm3 | 462 | 7 | 0.003940 | 0.3701 | 0.7349 | 0.007673 | 0.3760 | [-0.00062, 0.00624] |
| pbp_nfl_offense_pct_volatility_prior5 | 462 | 7 | 0.000579 | 0.5789 | 0.6119 | 0.023924 | 0.8318 | [0.00438, -0.00134] |

## 6. Multiple-testing ledger

- Ledger rows=114 (with p=114); global BH<=0.05: 24, global Holm<=0.05: 12; family BH<=0.05: 21, family Holm<=0.05: 19; min BH q global=0.0000, min Holm p global=0.0000.
- Ledger CSV: `research/freebuff_runs/fbq969_strat_reserve_sleeve_counterfactual_on_real_ticket_path_multiple_testing_ledger.csv`; feature candidates tested: 19 ({'f3': 8, 'historical': 5, 'local_pbp_nfl': 6}).

## 7. Verdict, gate and next branches

- **Gate:** primary_pass=False (logW median>0 & CI_low>0: False; maxDD median<0 & CI_high<0: False; block replication 2/3 >= 2); EDGE gate pass=False (F3 positive cells {'all_legs': False, 'positive_edge': False, 'top_decile_edge': False}, folds positive=False); F3 coverage gate=True.
- **Verdict: NO EDGE**. This is a staking-process claim on Blaine's fixed ticket selection, not ROI proof. Both directions were tested; the counterargument (market already prices signal, fees/spread exceed edge) is why no EDGE is claimed.
- **Limitations:** ticket path is 665 realized tickets / 73 ET dates with 28 wins, strongly selected long-shot combos; bootstrap blocks condition on this realized path; historical real-ticket paths before Sep-2026 do not exist; historical consensus_main closes are diagnostic book prices; local NBA/NHL/MLB PBP date coverage cannot fit Design B folds; cash-out proceeds are treated as realized payout.
- **Next branches:** (1) track a larger out-of-sample set of live combo tickets under both sizing rules prospectively to confirm the staking-process gain and survival effect; (2) test whether protected reserve + profit-only rollover changes ticket-selection behavior and long-run hit rates in a prospective shadow ledger; (3) improve F3 calibration inputs if any real-ask positive-edge cell emerges over a longer date sample.

## 8. Artifacts

- Script: `research/freebuff_runs/fbq969_strat_reserve_sleeve_counterfactual_on_real_ticket_path.py`
- Metrics: `research/freebuff_runs/fbq969_strat_reserve_sleeve_counterfactual_on_real_ticket_path.json`
- Preregistration: `research/freebuff_runs/fbq969_preregistration.json`
- Multiple-testing ledger: `research/freebuff_runs/fbq969_strat_reserve_sleeve_counterfactual_on_real_ticket_path_multiple_testing_ledger.csv`
- OOS preds: `research/freebuff_runs/fbq969_strat_reserve_sleeve_counterfactual_on_real_ticket_path_preds.csv` (kept only if EDGE or DEPLOYABLE FIX; current verdict NO EDGE)
- Runtime: 35.7s; temp work files deleted after frozen evaluator.
