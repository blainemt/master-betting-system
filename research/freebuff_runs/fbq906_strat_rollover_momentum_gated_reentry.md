# FBQ-906 - Momentum-gated stage-2 re-entry (re-enter only when late ask drifted UP) vs hold-to-settle combo

- **Verdict:** **NO EDGE** (confidence medium-high; deployable_fix=False).
- **Generated:** 2026-12-29T00:22:35.217688+00:00 (research only; no bets, no RFQs, no DB writes).
- **Parent:** FBQ-881 (NO EDGE; the non-rising-ask gate selected against favorable news). Branch A: reverse the gate so stage 2 re-enters only when the late ask drifted UP.

## 1. Strongest counterargument first

Conditioning re-entry on an UP-drifting late ask may simply be buying good news after the market already moved: drift-up pairs are re-bought at a HIGHER ask (a2r > a2o), pay a second taker fee, and the stage-1 cash that is NOT re-rolled (gate false) misses the late leg entirely while the single-fee combo still owns both legs; if drift-up pairs win only at the rate implied by their higher price, momentum gating cannot beat the combo after fees. The data are consistent with this on the primary (FAV) side: the frozen-gate momentum rollover ROI is -0.0371 vs single-fee combo +0.0116, and among FAV stage-1 winners the momentum gate-true pairs hit the late leg 62.5% vs 88.7% for gate-false pairs (gate-true is not better on FAV). The one positive signal is relative on the DOG side (momentum gating avoids some losing rollovers), but the level ROI is still < 0.

## 2. Design

- **Universe:** F3 real-Kalshi pregame single-leg panel (full multi-date quote_time_log joined to results.jsonl Dec-2026).
- **Pairing (reused from FBQ-881):** each early-settling game pairs with the latest-starting later game on the same ET slate_date whose tip is after the early settlement and whose game_key differs (nightcap rule).
- **Canonical leg:** highest latest-pregame-volume ticker per game; side variants **FAV** (higher ask side) and **DOG** (lower ask side).
- **Drift definition:** `drift = ask(t_entry2) - ask(t_entry1) = a2r - a2o` from real Kalshi snapshots. `a1` = stage-1 ask at entry; `a2o` = late-leg ask at stage-1 entry time t0; `a2r` = late-leg ask at stage-2 re-entry after early settlement t2.
- **Gate:** re-enter stage 2 only if `drift >= frozen threshold` (positive drift = late ask drifted UP); otherwise keep stage-1 cash.
- **Sweep and freeze:** swept positive thresholds [1, 2, 3, 5, 7, 10] cents on train 12-03..12-10 per variant, requiring >= 10 train re-entries; frozen thresholds: {"FAV": 2, "DOG": 1}. `0c_nonneg_ref` (drift>=0) is reported for reference only.
- **Fees:** exact Kalshi taker fee `ceil(7*p*(1-p)-1e-12)/100` per $1-face contract; the momentum rollover pays double fees (stage-1 entry ask + re-entry late ask). Combo reports single-fee primary and two-leg-fee sensitivity.
- **Placebo:** price-matched placebo at identical ask cents. Within each (variant, ET date, a2r rounded cent), h1==1 rows are selected with the same re-entry fraction as the real gate, preserving the exact ask-cent distribution and per-date count in expectation.
- **Secondary gate:** model-edge gate `model_l - a2o > 0` (no sweep, included in multiplicity).
- **Split:** train 2026-12-03..2026-12-10, test 2026-12-11..2026-12-27; zero game overlap verified (0 overlapping game_keys); Nov 28-29 excluded.

## 3. Data verification

- `f3_panel.parquet`: 67455 rows, 33736 tickers, 22 ET dates (2026-12-03..2026-12-27).
- `results.jsonl`: 34399 rows, 34399 unique tickers.
- Eligible F3 legs after spread/price/outcome/settlement filters: 63409 rows, 31782 tickers, 22 ET dates (2026-12-03..2026-12-27).
- Canonical games: 972. Nightcap pairs: 696 over 22 ET dates (unique late tickers 22).
- Valid pair-bets: 1052 rows (18 ET dates, 2026-12-03..2026-12-27); train 444 / test 608 (7 / 11 ET dates).
- Exclusions per variant: {"FAV": {"no_reentry_quote": 100, "no_open_quote": 32, "open_quote_invalid": 37, "reentry_quote_invalid": 1}, "DOG": {"no_reentry_quote": 100, "no_open_quote": 32, "open_quote_invalid": 37, "reentry_quote_invalid": 1}}

## 4. F3 coverage gate (CoS-064 guardrail 2)

- quote_time_log manifest: 589 files, 3370622 rows; matched F3 tickers with results: 31782; eligible ET dates: 22.
- gate_15_et_dates=True, gate_23k_legs=True -> **PASS**.

## 5. Train drift-threshold sweep and frozen thresholds

| Variant | Threshold | train n re-entry | train ROI (double fee) | train placebo ROI | train ROI- placebo | test n re-entry | test ROI (double fee) | test 95% two-way CI | test placebo ROI | test p(ROI>0) |
|---|---|---|---|---|---|---|---|---|---|---|
| FAV | (ref) 0c_nonneg_ref | 172 | -0.1830 | -0.1831 | +0.0001 | 242 | +0.0733 | [-0.0999, +0.3260] | +0.0733 | 0.1832 |
| FAV | 1c | 84 | -0.0318 | -0.0314 | -0.0004 | 31 | +0.0192 | [-0.1535, +0.2911] | +0.0204 | 0.3864 |
| FAV | 2c* | 23 | -0.0203 | -0.0205 | +0.0003 | 10 | -0.0371 | [-0.1923, +0.1293] | -0.0371 | 0.6669 |
| FAV | 3c | 9 | -0.0307 | -0.0307 | +0.0000 | 8 | -0.0395 | [-0.1947, +0.1224] | -0.0394 | 0.6809 |
| FAV | 5c | 0 | -0.0407 | -0.0407 | +0.0000 | 4 | -0.0466 | [-0.2012, +0.1059] | -0.0466 | 0.7195 |
| FAV | 7c | 0 | -0.0407 | -0.0407 | +0.0000 | 2 | -0.0422 | [-0.1884, +0.1093] | -0.0422 | 0.6989 |
| FAV | 10c | 0 | -0.0407 | -0.0407 | +0.0000 | 2 | -0.0422 | [-0.1884, +0.1093] | -0.0422 | 0.6989 |
| DOG | (ref) 0c_nonneg_ref | 138 | +1.3424 | +1.3177 | +0.0247 | 275 | -0.7647 | [-0.9932, -0.1653] | -0.7647 | 0.9867 |
| DOG | 1c* | 43 | +0.6404 | +0.6473 | -0.0069 | 58 | -0.1740 | [-0.5517, +0.2323] | -0.1740 | 0.8501 |
| DOG | 2c | 11 | -0.0265 | -0.0265 | +0.0000 | 11 | -0.2379 | [-0.5473, +0.0496] | -0.2379 | 0.9514 |
| DOG | 3c | 10 | -0.0265 | -0.0265 | +0.0000 | 3 | -0.2452 | [-0.5595, +0.0363] | -0.2452 | 0.9547 |
| DOG | 5c | 0 | -0.0163 | -0.0163 | +0.0000 | 2 | -0.2452 | [-0.5595, +0.0363] | -0.2452 | 0.9547 |
| DOG | 7c | 0 | -0.0163 | -0.0163 | +0.0000 | 2 | -0.2452 | [-0.5595, +0.0363] | -0.2452 | 0.9547 |
| DOG | 10c | 0 | -0.0163 | -0.0163 | +0.0000 | 2 | -0.2452 | [-0.5595, +0.0363] | -0.2452 | 0.9547 |

Pooled train sweep (both variants together, for transparency):

| Threshold | train n re-entry | train ROI | train placebo | test n re-entry | test ROI | test placebo |
|---|---|---|---|---|---|---|
| 0c_nonneg_ref | 310 | +0.5797 | +0.5673 | 517 | -0.3457 | -0.3457 |
| 1c | 127 | +0.3043 | +0.3079 | 89 | -0.0774 | -0.0768 |
| 2c | 34 | -0.0234 | -0.0235 | 21 | -0.1375 | -0.1375 |
| 3c | 19 | -0.0286 | -0.0286 | 11 | -0.1423 | -0.1423 |
| 5c | 0 | -0.0285 | -0.0285 | 6 | -0.1459 | -0.1459 |
| 7c | 0 | -0.0285 | -0.0285 | 4 | -0.1437 | -0.1437 |
| 10c | 0 | -0.0285 | -0.0285 | 4 | -0.1437 | -0.1437 |

## 6. Main results (OOS test 12-11..12-27, fee-adjusted dollars per $1 stake)

| Variant | Strategy | n | ET dates | ROI | 95% two-way cluster CI | p(ROI>0) | log-wealth (f=1%) |
|---|---|---|---|---|---|---|---|
| FAV | combo (single fee) | 304 | 11 | +0.0116 | [-0.3182, +0.3614] | 0.4493 | +0.0241 |
| FAV | combo (two-leg fee) | 304 | 11 | +0.0034 | [-0.3335, +0.3338] | 0.4725 | -0.0006 |
| FAV | rollover unconditional | 304 | 11 | +0.0045 | [-0.3421, +0.3496] | 0.4661 | +0.0027 |
| FAV | rollover momentum-gated (frozen thr) | 304 | 11 | -0.0371 | [-0.1772, +0.1385] | 0.6639 | -0.1197 |
| FAV | price-matched placebo (same cents) | 304 | 11 | -0.0371 | [-0.1858, +0.1275] | 0.6713 | -0.1196 |
| FAV | rollover model-edge gated | 304 | 11 | -0.0120 | [-0.1658, +0.1975] | 0.5405 | -0.0441 |
| FAV | price-matched placebo (edge gate) | 304 | 11 | -0.0120 | [-0.1718, +0.1856] | 0.5437 | -0.0441 |
| FAV | no-drift rollover | 304 | 11 | +0.0034 | [-0.3474, +0.3226] | 0.4749 | -0.0006 |
| DOG | combo (single fee) | 304 | 11 | -0.8025 | [-1.0000, -0.1830] | 0.9894 | -2.4668 |
| DOG | combo (two-leg fee) | 304 | 11 | -0.8043 | [-1.0000, -0.1881] | 0.9900 | -2.4717 |
| DOG | rollover unconditional | 304 | 11 | -0.8089 | [-1.0000, -0.1978] | 0.9886 | -2.4850 |
| DOG | rollover momentum-gated (frozen thr) | 304 | 11 | -0.1740 | [-0.5588, +0.2231] | 0.8520 | -0.5725 |
| DOG | price-matched placebo (same cents) | 304 | 11 | -0.1740 | [-0.5508, +0.2530] | 0.8380 | -0.5725 |
| DOG | rollover model-edge gated | 304 | 11 | -0.4665 | [-0.8476, +0.1717] | 0.9350 | -1.4587 |
| DOG | price-matched placebo (edge gate) | 304 | 11 | -0.4665 | [-0.8515, +0.1753] | 0.9266 | -1.4587 |
| DOG | no-drift rollover | 304 | 11 | -0.8043 | [-1.0000, -0.1659] | 0.9878 | -2.4717 |

Paired differences (OOS test):

| Variant | Difference | Mean diff | 95% date CI | p(diff>0) |
|---|---|---|---|---|
| FAV | momentum-gated - unconditional | -0.0416 | [-0.2652, +0.2192] | 0.6703 |
| FAV | momentum-gated - combo(single fee) | -0.0487 | [-0.2928, +0.2188] | 0.6989 |
| FAV | momentum-gated - price-matched placebo | -0.0000 | [-0.0001, +0.0000] | 1.0000 |
| FAV | edge-gated - unconditional | -0.0165 | [-0.2448, +0.2735] | 0.6121 |
| FAV | edge-gated - price-matched placebo | +0.0000 | [+0.0000, +0.0000] | 1.0000 |
| FAV | unconditional - no-drift | +0.0011 | [-0.0074, +0.0151] | 0.4203 |
| DOG | momentum-gated - unconditional | +0.6349 | [+0.2809, +0.8238] | 0.0002 |
| DOG | momentum-gated - combo(single fee) | +0.6286 | [+0.2640, +0.8320] | 0.0002 |
| DOG | momentum-gated - price-matched placebo | +0.0000 | [+0.0000, +0.0000] | 1.0000 |
| DOG | edge-gated - unconditional | +0.3423 | [+0.0774, +0.6691] | 0.0008 |
| DOG | edge-gated - price-matched placebo | +0.0000 | [+0.0000, +0.0000] | 1.0000 |
| DOG | unconditional - no-drift | -0.0046 | [-0.0167, +0.0000] | 1.0000 |

Train window summary (for reference):

| Variant | frozen thr | n | ROI combo(sf) | ROI uncond roll | ROI momentum-gated | ROI price-matched placebo | gate rate |
|---|---|---|---|---|---|---|---|
| FAV | 2c | 222 | -0.1899 | -0.2013 | -0.0203 | -0.0205 | 0.104 |
| DOG | 1c | 222 | +1.0364 | +1.3052 | +0.6404 | +0.6473 | 0.194 |

## 7. Placebos and drift diagnostic

- **Price-matched placebo (identical ask cents):** within each (variant, ET date, a2r rounded cent), stage-1 winners are selected at the same re-entry fraction as the real gate. The placebo uses the same double taker fees and keeps stage-1 cash when not selected. Every gated cell above is compared to its price-matched placebo. Where the gate fully partitions an ask-cent stratum (all stage-1 winners in a date/cent share the same gate), the placebo equals the gated strategy by construction.
- **Drift-outcome diagnostic (test, h1==1):** {"FAV": {"n_h1": 220, "n_gate_true": 8, "p_h2_given_h1_gate_true": 0.625, "mean_pnl_mom_given_h1_gate_true": 0.2165874909389861, "n_gate_false": 212, "p_h2_given_h1_gate_false": 0.8867924528301887, "mean_pnl_roll_given_h1_gate_false": 0.3945044607152373, "mean_pnl_mom_keep_cash_given_h1_gate_false": 0.33488307506936077}, "DOG": {"n_h1": 83, "n_gate_true": 14, "p_h2_given_h1_gate_true": 0.7857142857142857, "mean_pnl_mom_given_h1_gate_true": 3.1504138717561547, "n_gate_false": 69, "p_h2_given_h1_gate_false": 0.0, "mean_pnl_roll_given_h1_gate_false": -1.0, "mean_pnl_mom_keep_cash_given_h1_gate_false": 1.7972160787625908}}
- **Multiplicity caveat:** the only BH/Holm-significant cells are DOG paired differences of momentum-gated/edge-gated vs unconditional/combo (loss-reduction vs a very negative baseline); no level ROI cell is positive and significant.
- **Ask-cent stratum diagnostic (test, h1==1, bins with n>=5):**
| Variant | ask cent | n | gate true | gate rate | h2 (gate true) | h2 (gate false) |
|---|---|---|---|---|---|---|
| FAV | 53 | 5 | 0 | 0.000 | NA | 1.000 |
| FAV | 54 | 14 | 0 | 0.000 | NA | 1.000 |
| FAV | 56 | 5 | 0 | 0.000 | NA | 1.000 |
| FAV | 57 | 19 | 0 | 0.000 | NA | 0.000 |
| FAV | 58 | 5 | 5 | 1.000 | 0.400 | NA |
| FAV | 59 | 5 | 0 | 0.000 | NA | 0.000 |
| FAV | 73 | 7 | 0 | 0.000 | NA | 1.000 |
| FAV | 87 | 62 | 0 | 0.000 | NA | 1.000 |
| FAV | 97 | 10 | 0 | 0.000 | NA | 1.000 |
| FAV | 98 | 50 | 2 | 0.040 | 1.000 | 1.000 |
| FAV | 99 | 33 | 0 | 0.000 | NA | 1.000 |
| DOG | 2 | 7 | 0 | 0.000 | NA | 0.000 |
| DOG | 3 | 17 | 0 | 0.000 | NA | 0.000 |
| DOG | 14 | 36 | 0 | 0.000 | NA | 0.000 |
| DOG | 44 | 9 | 9 | 1.000 | 1.000 | NA |

## 8. Feature discovery (>=2 new candidates, strict WF OOS + BH/Holm)

- New candidates (not used in FBQ-881): `early_margin_abs` / `early_total_score` (games tables score margin/total of the early game), `early_settle_lag_min` (tip -> settlement minutes), `late_ask_vol_1h` / `late_ask_range_1h` (DuckDB quote_time_log pre-entry ask volatility/range), `late_quote_density_re` (DuckDB quote count in the first hour after settlement), `late_model_edge_re` (model_p - a2r).
- Feature coverage: {"early_margin_abs": 0.07604562737642585, "early_total_score": 0.07604562737642585, "early_settle_lag_min": 1.0, "late_ask_vol_1h": 1.0, "late_ask_range_1h": 1.0, "late_quote_density_re": 1.0, "late_model_edge_re": 0.9543726235741445}
- Direction learned on train 12-03..12-10; signed Spearman OOS on test 12-11..12-27 with ET-date cluster bootstrap; BH/Holm across every cell.

| Feature | Target | train rho | sign | OOS signed rho | OOS p | n train/OOS |
|---|---|---|---|---|---|---|
| early_margin_abs | gate | +0.123 | +1 | +0.082 | 0.2819 | 20/60 |
| early_margin_abs | late_hit | +0.000 | +1 | +0.000 | 1.0000 | 20/60 |
| early_margin_abs | pnl_mom_vs_roll | +0.166 | +1 | +0.015 | 0.4503 | 20/60 |
| early_total_score | gate | -0.219 | -1 | -0.166 | 0.9725 | 20/60 |
| early_total_score | late_hit | +0.000 | +1 | +0.000 | 1.0000 | 20/60 |
| early_total_score | pnl_mom_vs_roll | +0.234 | +1 | -0.019 | 0.5527 | 20/60 |
| early_settle_lag_min | gate | -0.017 | -1 | -0.029 | 0.7271 | 444/608 |
| early_settle_lag_min | late_hit | +0.000 | +1 | +0.000 | 1.0000 | 444/608 |
| early_settle_lag_min | pnl_mom_vs_roll | +0.060 | +1 | +0.028 | 0.2419 | 444/608 |
| late_ask_vol_1h | gate | -0.163 | -1 | -0.231 | 0.9995 | 444/608 |
| late_ask_vol_1h | late_hit | -0.234 | -1 | -0.047 | 0.9400 | 444/608 |
| late_ask_vol_1h | pnl_mom_vs_roll | +0.119 | +1 | -0.040 | 0.6937 | 444/608 |
| late_ask_range_1h | gate | -0.138 | -1 | -0.259 | 1.0000 | 444/608 |
| late_ask_range_1h | late_hit | +0.028 | +1 | +0.031 | 0.0510 | 444/608 |
| late_ask_range_1h | pnl_mom_vs_roll | -0.040 | -1 | +0.060 | 0.2209 | 444/608 |
| late_quote_density_re | gate | -0.053 | -1 | -0.004 | 0.5277 | 444/608 |
| late_quote_density_re | late_hit | +0.000 | +1 | +0.000 | 1.0000 | 444/608 |
| late_quote_density_re | pnl_mom_vs_roll | -0.004 | -1 | -0.029 | 0.6667 | 444/608 |
| late_model_edge_re | gate | -0.097 | -1 | -0.169 | 0.7196 | 444/560 |
| late_model_edge_re | late_hit | +0.005 | +1 | +0.308 | 0.2214 | 444/560 |
| late_model_edge_re | pnl_mom_vs_roll | -0.042 | -1 | +0.100 | 0.3553 | 444/560 |

## 9. Brier / log-loss gate

- {"n_legs": 1042, "brier_model": 0.11236599746031949, "brier_kalshi_mid": 0.11803387715930902, "brier_delta_model_minus_mid": -0.005667879698989534, "logloss_model": 0.3537116060793998, "logloss_kalshi_mid": 0.3625957787318331, "model_beats_mid_brier": true, "model_beats_mid_logloss": true, "b1_market_close_available": false, "two_baseline_brier_gate_ok": false, "b1_market_close_note": "canonical legs mix moneyline/spread/total/prop markets; book_game_snapshots_dec h2h consensus close does not cover the canonical prop/spread/total leg universe and there is no separate closing-price vintage per canonical ticker, so the two-baseline Brier gate cannot be certified"}

## 10. Multiple testing + gate

- Registered cells: 61 (strategy levels/diffs/sweep cells + 21 feature cells); BH q<=0.05: 3; Holm q<=0.05: 3.
- Verdict gate metrics: {"best_variant": "FAV", "oos_n": 304, "oos_dates": 11, "mom_roi": -0.03707923736113037, "mom_ci95_twoway": [-0.17719133938687032, 0.1384660865585182], "uncond_roi": 0.004498834207704641, "combo_roi": 0.011613733141551744, "placebo_matched_roi": -0.0370568873294062, "edge_gated_roi": -0.012000863451826108, "q_bh": 1.0, "q_holm": 1.0, "brier_gate_ok": false, "edge_gate_date_met": false, "beats_uncond_combo_placebo": false}
- EDGE gate components: OOS n>=50: True; OOS ET dates>=15: False (test window has 11 eligible dates); momentum-gated ROI>0 with CI lower bound>0: False; BH/Holm q<=0.05: False; Brier two-baseline gate: False; beats unconditional & combo & price-matched placebo: False.

## 11. Verdict

**NO EDGE** - confidence medium-high. Momentum-gated re-entry (re-enter stage 2 only when the late ask drifted UP) does **not** beat the single-fee hold-to-settle combo, unconditional rollover, or the price-matched placebo after exact fees on the OOS test window. Best OOS variant FAV: momentum-gated ROI -0.0371 (95% two-way cluster CI [-0.1772, +0.1385]), vs unconditional rollover +0.0045, single-fee combo +0.0116 and price-matched placebo -0.0371. Frozen train thresholds were {"FAV": 2, "DOG": 1}; the gate re-entered 10 of 304 test bets (0.033; 8 of 220 stage-1 winners on FAV), so most stage-1 winners were parked in cash. The formal EDGE gate also fails date coverage (test window has 11 eligible ET dates vs >=15), the ROI CI lower bound is <=0, BH/Holm q=1.000/1.000, and the two-baseline Brier gate cannot be certified because no separate B1_market_close vintage exists for the mixed-market canonical leg universe (the model beats Kalshi mid on both Brier and log-loss).

Why it missed: (1) drift-up pairs are re-bought at a higher ask and pay a second taker fee, so on the primary FAV side the frozen-gate momentum rollover ROI is negative and below the single-fee combo; (2) gating leaves most stage-1 winners un-rolled (cash), skipping the late leg that the single-fee combo still holds; (3) the test window is short (11 eligible ET dates) and the price-matched placebo at identical ask cents is equal or slightly better, so there is no momentum signal beyond ask level. Caveat reported honestly: on the DOG side, momentum-gated minus unconditional (+0.6349) and momentum-gated minus combo (+0.6286) paired differences pass BH/Holm (q_BH=0.0061, q_Holm=0.0122), because the gate avoids re-rolling DOG stage-1 winners whose late leg did not drift up (those gate-false DOG pairs hit 0.0%); however the DOG momentum-gated level ROI is still -0.1740 and the DOG stage-1 entry itself has negative EV, so this is a relative loss reduction, not a positive ROI edge.

Two next branches: (A) test a continuous drift/order-flow score (e.g. quote_time_log ask drift over multiple snapshots, combined with model-edge change) on a longer multi-month quote_time_log window with >=15 test ET dates; (B) test maker/limit execution (sell stage-1 winners at the bid before settlement or post resting bids at re-entry) with the empirical maker fill-conditional adverse-selection simulator (`fbq667_work/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) so fill adverse selection is priced in.

Artifacts: `/workspace/master-betting/research/freebuff_runs/fbq906_strat_rollover_momentum_gated_reentry.json`, `/workspace/master-betting/research/freebuff_runs/fbq906_strat_rollover_momentum_gated_reentry.md`, script `/workspace/master-betting/research/freebuff_runs/fbq906_strat_rollover_momentum_gated_reentry.py`.