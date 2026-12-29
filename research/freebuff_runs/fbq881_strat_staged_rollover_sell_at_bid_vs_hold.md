# FBQ-881 - Staged rollover (drift-conditioned re-entry) vs hold-to-settle combo at real asks

- **Verdict:** **NO EDGE** (confidence medium-high; deployable_fix=False).
- **Generated:** 2026-12-28T17:34:58.610988+00:00 (research only; no bets, no RFQs, no DB writes).
- **Parent:** FBQ-863 was INCONCLUSIVE (zero eligible combo tickets). This child rebuilds sequential pairs from the F3 single-leg real-ask panel.

## 1. Strongest counterargument first

Conditioning on the late leg ask not drifting up may simply select against good news: when the late ask rises, the market has learned the late side is more likely to win, so skipping those re-entries discards winners; the rollover also pays two taker fees and re-buys at the post-settlement ask while the combo pays one fee upfront. The data are consistent with this: the drift-conditioned rollover has lower OOS ROI than both unconditional rollover and the combo; among FAV stage-1 winners, gate-false (ask drifted up) pairs hit late 88.5% vs 87.6% for gate-true, and among DOG stage-1 winners they hit 78.6% vs 0.0%, so skipping gate-false pairs discards the pairs where the unconditional rollover earned its largest P&L.

## 2. Design

- **Universe:** F3 real-Kalshi pregame single-leg panel (full multi-date quote_time_log joined to results.jsonl Dec-2026).
- **Pairing (pre-registered):** for each early-settling game, pair with the **latest-starting later game** on the same ET slate_date whose tip is after the early game's max settlement and game_key differs (nightcap rule).
- **Canonical leg:** highest latest-pregame-volume ticker per game; two side variants: **FAV** (higher ask side) and **DOG** (lower ask side).
- **Quotes:** stage-1 ask = latest pregame real ask; stage-2 open ask = latest valid quote at/before t0 (<=6h stale); stage-2 re-entry ask = earliest valid quote at/after stage-1 settlement and before late tip (<=3h stale). Spread <= 0.05, ask in [0.01,0.99].
- **Fees:** exact Kalshi taker fee ceil(7*p*(1-p)-1e-12)/100 per $1-face contract. Taker only; no maker-ROI claim.
- **Strategies (per $1 stake):** hold-to-settle combo (primary = product of raw asks + one taker fee; sensitivity = two-leg-fee = no-drift rollover); unconditional rollover (roll all stage-1 winnings at re-entry ask); drift-conditioned rollover (roll only if a2r <= a2o, else keep stage-1 cash).
- **Split:** train 2026-12-03..2026-12-10, test 2026-12-11..2026-12-27; zero game overlap verified (0 overlapping game_keys); Nov 28-29 excluded.

## 3. Data verification

- `f3_panel.parquet`: 67455 rows, 33736 tickers, 22 ET dates (2026-12-03..2026-12-27).
- `results.jsonl`: 34399 rows, 34399 unique tickers.
- Eligible F3 legs after spread/price/outcome/settlement filters: 63409 rows, 31782 tickers, 22 ET dates (2026-12-03..2026-12-27).
- Canonical games: 972. Nightcap game pairs: 696 over 22 ET dates (unique late tickers 22).
- Valid pair-bets: 1052 rows (18 ET dates, 2026-12-03..2026-12-27); train 444 / test 608 (7 / 11 ET dates).
- Exclusions per variant: {"FAV": {"no_reentry_quote": 100, "no_open_quote": 32, "open_quote_invalid": 37, "reentry_quote_invalid": 1}, "DOG": {"no_reentry_quote": 100, "no_open_quote": 32, "open_quote_invalid": 37, "reentry_quote_invalid": 1}}

## 4. F3 coverage gate (CoS-064 guardrail 2)

- quote_time_log manifest: 575 files, 3289374 rows; matched F3 tickers with results: 31782; eligible ET dates: 22.
- gate_15_et_dates=True, gate_23k_legs=True -> **PASS**.

## 5. Main results (OOS test 12-11..12-27, fee-adjusted dollars per $1 stake)

| Variant | Strategy | n | ET dates | ROI | 95% two-way cluster CI | p(ROI>0) | log-wealth (f=1%) |
|---|---|---|---|---|---|---|---|
| FAV | combo (single fee) | 304 | 11 | +0.0116 | [-0.3317, +0.3408] | 0.4529 | +0.0241 |
| FAV | combo (two-leg fee) | 304 | 11 | +0.0034 | [-0.3437, +0.3472] | 0.4693 | -0.0006 |
| FAV | rollover unconditional | 304 | 11 | +0.0045 | [-0.3456, +0.3319] | 0.4741 | +0.0027 |
| FAV | rollover drift-conditioned | 304 | 11 | -0.0483 | [-0.3530, +0.1763] | 0.6285 | -0.1560 |
| FAV | random-gate placebo | 304 | 11 | -0.0514 | [-0.3704, +0.1744] | 0.6497 | -0.1649 |
| FAV | no-drift rollover | 304 | 11 | +0.0034 | [-0.3410, +0.3552] | 0.4703 | -0.0006 |
| DOG | combo (single fee) | 304 | 11 | -0.8025 | [-1.0000, -0.1685] | 0.9892 | -2.4668 |
| DOG | combo (two-leg fee) | 304 | 11 | -0.8043 | [-1.0000, -0.1676] | 0.9892 | -2.4717 |
| DOG | rollover unconditional | 304 | 11 | -0.8089 | [-1.0000, -0.2180] | 0.9912 | -2.4850 |
| DOG | rollover drift-conditioned | 304 | 11 | -0.8801 | [-1.0000, -0.5628] | 1.0000 | -2.6926 |
| DOG | random-gate placebo | 304 | 11 | -0.8823 | [-1.0000, -0.5719] | 1.0000 | -2.6986 |
| DOG | no-drift rollover | 304 | 11 | -0.8043 | [-1.0000, -0.1919] | 0.9894 | -2.4717 |

Paired differences (OOS test):

| Variant | Difference | Mean diff | 95% date CI | p(diff>0) |
|---|---|---|---|---|
| FAV | drift-cond - unconditional | -0.0528 | [-0.2406, +0.0225] | 0.8812 |
| FAV | drift-cond - combo(single fee) | -0.0599 | [-0.2468, +0.0219] | 0.8946 |
| FAV | drift-cond - random-gate placebo | +0.0031 | [+0.0001, +0.0098] | 0.0002 |
| FAV | unconditional - no-drift | +0.0011 | [-0.0076, +0.0150] | 0.4279 |
| DOG | drift-cond - unconditional | -0.0712 | [-0.3297, +0.0962] | 0.7163 |
| DOG | drift-cond - combo(single fee) | -0.0776 | [-0.3699, +0.0948] | 0.7277 |
| DOG | drift-cond - random-gate placebo | +0.0023 | [-0.0003, +0.0115] | 0.3519 |
| DOG | unconditional - no-drift | -0.0046 | [-0.0176, +0.0000] | 1.0000 |

Train window summary (for reference):

| Variant | n | ROI combo(sf) | ROI uncond roll | ROI drift-cond | gate rate |
|---|---|---|---|---|---|
| FAV | 222 | -0.1899 | -0.2013 | -0.2103 | 0.622 |
| DOG | 222 | +1.0364 | +1.3052 | +0.6486 | 0.806 |

## 6. Placebos and drift diagnostic

- **Random-gate placebo (price-matched):** same per-date re-entry count as the actual drift gate, chosen uniformly at random among stage-1-hit rows (20 draws). Drift-conditioned minus placebo is shown in the paired-difference table above.
- **No-drift rollover / two-leg-fee combo:** unconditional rollover re-priced at the late open ask; its difference vs unconditional isolates the cost of ask drift at re-entry.
- **Drift-outcome diagnostic (test, h1==1):** {"FAV": {"n_h1": 220, "p_h2_given_h1_gate_true": 0.8762886597938144, "n_gate_true": 194, "p_h2_given_h1_gate_false": 0.8846153846153846, "n_gate_false": 26, "mean_pnl_cond_given_h1_gate_true": 0.32147139288800547, "mean_pnl_cond_given_h1_gate_false": 0.2675864689177384, "mean_pnl_roll_given_h1_gate_false": 0.8846998222641982}, "DOG": {"n_h1": 83, "p_h2_given_h1_gate_true": 0.0, "n_gate_true": 69, "p_h2_given_h1_gate_false": 0.7857142857142857, "n_gate_false": 14, "mean_pnl_cond_given_h1_gate_true": -1.0, "mean_pnl_cond_given_h1_gate_false": 1.6040237943541817, "mean_pnl_roll_given_h1_gate_false": 3.1504138717561547}}
  Interpretation: pairs where the late ask drifted **up** (gate false) had a **higher** late-leg hit rate than pairs with no drift-up, so the drift filter skips winners and lowers realized ROI.

## 7. Feature discovery (>=2 new candidates, strict WF OOS + BH/Holm)

- New candidates: `stage_gap_min` (re-entry -> late tip gap), `late_spread_re` (re-entry spread), `late_open_ask` (price level), `late_rest_days` / `late_b2b` (schedule/fatigue from nba/nhl games), `late_recent_margin5` (form/hidden luck), `late_prev_dnp` (box-score rotation DNP count).
- Direction learned on train 12-03..12-10; signed Spearman OOS on test 12-11..12-27 with ET-date cluster bootstrap; BH/Holm across every cell.

| Feature | Target | train rho | sign | OOS signed rho | OOS p | n train/OOS |
|---|---|---|---|---|---|---|
| stage_gap_min | gate | +0.190 | +1 | +0.287 | 0.0135 | 444/608 |
| stage_gap_min | late_hit | +0.000 | +1 | +0.000 | 1.0000 | 444/608 |
| stage_gap_min | pnl_cond_vs_roll | -0.130 | -1 | -0.137 | 0.9585 | 444/608 |
| late_spread_re | gate | -0.179 | -1 | +0.161 | 0.1134 | 444/608 |
| late_spread_re | late_hit | -0.227 | -1 | -0.551 | 1.0000 | 444/608 |
| late_spread_re | pnl_cond_vs_roll | -0.033 | -1 | +0.117 | 0.0650 | 444/608 |
| late_open_ask | gate | -0.114 | -1 | -0.111 | 0.9865 | 444/608 |
| late_open_ask | late_hit | +0.306 | +1 | +0.801 | 0.0070 | 444/608 |
| late_open_ask | pnl_cond_vs_roll | -0.156 | -1 | +0.013 | 0.2759 | 444/608 |
| late_recent_margin5 | gate | -0.337 | -1 | +0.077 | 0.1939 | 110/114 |
| late_recent_margin5 | late_hit | +0.000 | +1 | +0.000 | 1.0000 | 110/114 |
| late_recent_margin5 | pnl_cond_vs_roll | +0.329 | +1 | -0.167 | 0.9965 | 110/114 |
| late_prev_dnp | gate | -0.337 | -1 | +0.092 | 0.0755 | 110/114 |
| late_prev_dnp | late_hit | +0.000 | +1 | +0.000 | 1.0000 | 110/114 |
| late_prev_dnp | pnl_cond_vs_roll | +0.329 | +1 | -0.047 | 0.6362 | 110/114 |

## 8. Brier / log-loss gate

- {"n_legs": 1042, "brier_model": 0.11236599746031949, "brier_kalshi_mid": 0.11803387715930902, "brier_delta_model_minus_mid": -0.005667879698989534, "logloss_model": 0.3537116060793998, "logloss_kalshi_mid": 0.3625957787318331, "model_beats_mid_brier": true, "model_beats_mid_logloss": true, "b1_market_close_available": false, "two_baseline_brier_gate_ok": false, "b1_market_close_note": "no separate closing-price vintage beyond latest pregame snapshot; B1_market_close proxy = latest pregame mid, so the two-baseline Brier gate cannot be separately satisfied"}

## 9. Multiple testing + gate

- Registered cells: 27 (12 strategy + 15 feature); BH q<=0.05: 0; Holm q<=0.05: 0.
- Verdict gate metrics: {"best_variant": "FAV", "oos_n": 304, "oos_dates": 11, "cond_roi": -0.04828059732850572, "cond_ci_low": -0.3529904140177399, "uncond_roi": 0.004498834207704641, "combo_roi": 0.011613733141551744, "q_bh": 1.0, "q_holm": 1.0, "brier_gate_ok": false, "edge_gate_date_met": false}
- EDGE gate components: OOS n>=50: True; OOS ET dates>=15: False (test window has 11 eligible dates); drift-cond ROI>0 with CI lower bound>0: False; BH/Holm q<=0.05: False; Brier gate: False; beats uncond & combo: False.

## 10. Verdict

**NO EDGE** - confidence medium-high. The drift-conditioned rollover does **not** beat unconditional rollover or the hold-to-settle combo after fees. On the OOS test window the drift-conditioned strategy ROI is -0.0483 (FAV), vs unconditional rollover +0.0045 and single-fee combo +0.0116. The conditioning rule skips pairs where the market moved the late ask **up** (good news); among FAV stage-1 winners those gate-false pairs hit late 88.5% (vs 87.6% gate-true) and earned a much larger unconditional rollover P&L (+0.88 per $1) than keeping cash (+0.27). The rollover also pays two taker fees and re-buys at the post-settlement ask. The formal EDGE gate also fails date coverage (test window has 11 eligible ET dates vs the >=15 requirement; 14 calendar dates with games in 12-11..12-27), the drift-conditioned ROI CI lower bound is < 0 and BH/Holm q=1.0, and B1_market_close is not separately reconstructable (the model does beat Kalshi mid on Brier 0.1124 vs 0.1180 and log-loss 0.3537 vs 0.3626, but the two-baseline Brier gate cannot be certified).

Why it missed: (1) conditioning on a non-rising ask is adverse selection against favorable news (drift-up pairs win more often); (2) double taker fees plus re-entry at the post-result ask make the rollover more expensive than the single-fee combo; (3) the test window is short (11-12 eligible ET dates) so any edge would be hard to certify.

Two next branches: (A) test **reverse** conditioning / momentum gating (re-enter only when the late ask drifted UP or the late leg's model edge improved) on a longer multi-month quote_time_log window; (B) use **maker/limit sell-at-bid** execution with the empirical maker fill-conditional adverse-selection simulator (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) to test whether selling stage-1 winners at the bid before settlement changes the rollover economics.

Artifacts: `/workspace/master-betting/research/freebuff_runs/fbq881_strat_staged_rollover_sell_at_bid_vs_hold.json`, `/workspace/master-betting/research/freebuff_runs/fbq881_strat_staged_rollover_sell_at_bid_vs_hold.md`, script `/workspace/master-betting/research/freebuff_runs/fbq881_strat_staged_rollover_sell_at_bid_vs_hold.py`.