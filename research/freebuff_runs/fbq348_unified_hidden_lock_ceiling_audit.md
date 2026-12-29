# FBQ-348 — Unified Hidden Lock Detector & Empirical Hit-Rate Ceiling Audit (35–65c ask band)

**Verdict: NO EDGE**  
Generated: 2026-12-23T09:38:39  
Band: ask in [0.35, 0.65]. One row per line side. Read-only inputs only.

## 1. What was tested

Hypothesis: verified real-information triggers (stale sharp-book steam, confirmed injury/usage shock, confirmed goalie/lineup shock, broken alt-ladder convexity) gated by Venn-Abers lower bound `p_low` beat raw `model_p` selection inside the 35–65c ask band, and reveal an empirical >=80% / >=90% realized hit-rate ceiling.

Selectors compared head-to-head:

- **(A) Naive High-Gap Model**: `model_p >= 0.80/0.85/0.90/0.95`, no external trigger. A sensitivity using uncalibrated raw model probabilities (`naive_raw`) is also reported to expose overconfidence.

- **(B) Information-Triggered Hidden Lock Detector**: requires >=1 verified trigger AND `p_low >= 0.50..0.80`.

- **Historical walk-forward folds** (zero gid overlap; Nov 28–29 excluded): NBA F1 2023-24→2024-25, F2 2023-24..2024-25→2025-26; NHL F1/F2 plus F3 2023-24..2025-26→2026-27 YTD (through 2026-10-20); NFL F1 2023→2024, F2 2023–24→2025.

- **Model**: LightGBM (150 trees) on pregame-only features, trained per fold; Venn-Abers interval fitted on 3-fold grouped out-of-fold predictions; `model_p` = Venn-Abers calibrated point, `p_low` = lower bound (`1 - p_high_over` for under sides).

- **Forward check**: zero-refit Dec 1–16 2026 real Kalshi asks (`ess003_forward_realask_S1_under_all_props.csv`), using a frozen historical F2 Venn-Abers map for `p_low` and a game-level injury/Out trigger from the official injury file (Dec 8–17).


### Leakage audit note

Two leakage issues were found and removed before the final run: (1) an earlier feature selector accidentally included the price columns `ask_over`/`ask_under` for NHL/NFL; (2) in `fs_nfl_contracts_features.parquet`, `route_proxy_prior` is byte-identical to the current-game `route_proxy` (corr 1.000). The final models exclude both and use only pregame features. The final result has no positive edge; the pre-fix run was discarded.

## 2. Panel and trigger coverage

| Sport | Lines | Seasons | Band rows F1 / F2 / F3 | Band mean ask | Band mean model_p | Band realized hit |
|---|---:|---|---|---|---:|---:|
| NBA | 73,146 | 2024-25:25016, 2023-24:24582, 2025-26:23548 | 47419 / 44836 | 0.528 | 0.498 | 0.494 |
| NHL | 14,198 | 2026-27:4147, 2023-24:3981, 2025-26:3062, 2024-25:3008 | 5230 / 5237 / 6450 | 0.515 | 0.493 | 0.481 |
| NFL | 40,781 | 2025:14584, 2024:13568, 2023:12629 | 22994 / 28454 | 0.529 | 0.500 | 0.496 |

**Trigger coverage by fold (share of band rows):**

| Fold | Steam | Lineup/goalie | Broken ladder | Injury/usage | Any trigger |
|---|---:|---:|---:|---:|---:|
| NBA_F1 | 0.327% | 0.000% | 0.000% | 0.000% | 0.327% |
| NBA_F2 | 0.705% | 0.000% | 0.000% | 0.000% | 0.705% |
| NHL_F1 | 0.210% | 36.807% | 0.000% | 0.000% | 36.864% |
| NHL_F2 | 1.279% | 41.340% | 0.000% | 0.000% | 42.028% |
| NHL_F3 | 1.938% | 37.814% | 0.000% | 0.000% | 38.822% |
| NFL_F1 | 0.074% | 0.000% | 0.000% | 0.000% | 0.074% |
| NFL_F2 | 1.286% | 0.000% | 0.004% | 0.000% | 1.290% |

Data limits: historical prices are sportsbook-implied ask proxies, not Kalshi asks; injury/usage files cover only 2026-12-08..17 (forward only); historical NBA main lines have one rung per row so broken-ladder is not computable there; only events with >=2 sharp-book snapshots get a steam signal; NCAAB has no historical player-prop prices/outcomes in the supplied files.

## 3. Head-to-head selector results (all reported cells with n >= 30)

Every row reports `mean(ask)`, `mean(model_p)`, `realized_hit_rate`, `realized - ask`, `realized - model_p`, post-fee ROI (taker & maker), Clopper-Pearson hit CI, date-clustered ROI CI, and BH q where tested.

| Cell | n | /wk | mean ask | mean model_p | mean p_low | hit | CP95 hit | hit-ask | hit-model | ROI taker | ROI maker | date ROI CI | BH q |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---:|
| NBA_F1_all_band | 47,419 | 1918.7 | 0.528 | 0.498 | 0.494 | 0.493 | [0.489, 0.498] | -3.5pp | -0.5pp | -9.9% | -8.3% | [-10.1, -9.8] | — |
| NBA_F1_trigger_plow>=0.5 | 65 | 4.6 | 0.546 | 0.540 | 0.535 | 0.492 | [0.366, 0.619] | -5.3pp | -4.8pp | -13.0% | -11.4% | [-34.3, +9.1] | 1.000 |
| NBA_F2_all_band | 44,836 | 1814.2 | 0.528 | 0.498 | 0.493 | 0.494 | [0.489, 0.499] | -3.4pp | -0.4pp | -9.9% | -8.2% | [-10.0, -9.7] | — |
| NBA_F2_trigger_plow>=0.5 | 115 | 4.8 | 0.552 | 0.536 | 0.532 | 0.530 | [0.435, 0.624] | -2.2pp | -0.6pp | -7.3% | -5.7% | [-22.2, +9.5] | 1.000 |
| NHL_F1_all_band | 5,230 | 187.7 | 0.515 | 0.496 | 0.485 | 0.485 | [0.472, 0.499] | -3.0pp | -1.1pp | -9.3% | -7.6% | [-10.2, -8.4] | — |
| NHL_F1_trigger_plow>=0.5 | 654 | 23.5 | 0.528 | 0.541 | 0.530 | 0.508 | [0.469, 0.547] | -2.0pp | -3.4pp | -7.3% | -5.6% | [-15.8, +1.3] | 1.000 |
| NHL_F1_trigger_plow>=0.55 | 95 | 3.6 | 0.565 | 0.600 | 0.584 | 0.547 | [0.442, 0.650] | -1.8pp | -5.2pp | -6.4% | -4.8% | [-26.2, +12.6] | 1.000 |
| NHL_F2_all_band | 5,237 | 191.9 | 0.514 | 0.495 | 0.479 | 0.479 | [0.465, 0.493] | -3.5pp | -1.6pp | -10.3% | -8.5% | [-11.1, -9.4] | — |
| NHL_F2_trigger_plow>=0.5 | 994 | 36.8 | 0.528 | 0.544 | 0.532 | 0.525 | [0.494, 0.557] | -0.3pp | -1.8pp | -4.1% | -2.3% | [-10.4, +1.9] | 1.000 |
| NHL_F2_trigger_plow>=0.55 | 262 | 9.8 | 0.551 | 0.602 | 0.575 | 0.538 | [0.476, 0.600] | -1.2pp | -6.4pp | -5.7% | -4.0% | [-15.8, +5.8] | 1.000 |
| NHL_F2_trigger_plow>=0.6 | 40 | 1.8 | 0.586 | 0.656 | 0.645 | 0.525 | [0.361, 0.685] | -6.1pp | -13.1pp | -13.4% | -12.0% | [-36.5, +8.7] | 1.000 |
| NHL_F3_all_band | 6,450 | 3473.1 | 0.515 | 0.490 | 0.482 | 0.479 | [0.467, 0.491] | -3.6pp | -1.1pp | -10.5% | -8.8% | [-11.4, -9.9] | — |
| NHL_F3_trigger_plow>=0.5 | 1,190 | 640.8 | 0.532 | 0.557 | 0.551 | 0.494 | [0.465, 0.523] | -3.8pp | -6.3pp | -10.5% | -8.9% | [-17.1, -3.6] | 1.000 |
| NHL_F3_trigger_plow>=0.55 | 274 | 147.5 | 0.568 | 0.629 | 0.619 | 0.496 | [0.436, 0.557] | -7.1pp | -13.2pp | -15.5% | -14.1% | [-23.5, -7.2] | 1.000 |
| NHL_F3_trigger_plow>=0.6 | 244 | 131.4 | 0.569 | 0.635 | 0.626 | 0.504 | [0.440, 0.568] | -6.5pp | -13.0pp | -14.5% | -13.0% | [-24.0, -5.8] | 1.000 |
| NHL_F3_trigger_plow>=0.65 | 56 | 30.1 | 0.581 | 0.697 | 0.691 | 0.518 | [0.380, 0.653] | -6.3pp | -17.9pp | -13.9% | -12.4% | [-31.9, +16.2] | 1.000 |
| NFL_F1_all_band | 22,994 | 1319.3 | 0.527 | 0.499 | 0.479 | 0.493 | [0.487, 0.500] | -3.4pp | -0.6pp | -9.9% | -8.2% | [-10.0, -9.7] | — |
| NFL_F1_naive_raw>=0.8 | 84 | 5.0 | 0.529 | 0.680 | 0.590 | 0.298 | [0.203, 0.407] | -23.1pp | -38.2pp | -45.8% | -44.8% | [-71.6, -8.4] | 1.000 |
| NFL_F2_all_band | 28,454 | 1632.6 | 0.530 | 0.500 | 0.495 | 0.497 | [0.492, 0.503] | -3.3pp | -0.2pp | -9.6% | -7.9% | [-9.7, -9.5] | — |
| NFL_F2_trigger_plow>=0.5 | 131 | 7.5 | 0.548 | 0.527 | 0.524 | 0.542 | [0.453, 0.629] | -0.6pp | +1.5pp | -4.6% | -2.8% | [-26.5, +12.4] | 1.000 |

Note: calibrated `model_p` never reaches 0.80 on >=30 rows in any band cell except the uncalibrated NFL raw sensitivity (n=84, F1) which loses badly: hit 29.8% vs model 68.0% (overconfidence gap -38.2pp), taker ROI -45.8%.

### Trigger-specific cells (n >= 5)

| Cell | n | mean ask | mean model_p | hit | hit-ask | hit-model | ROI taker | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA_F1_steam_all | 155 | 0.540 | 0.498 | 0.503 | -3.7pp | +0.5pp | -10.2% | 1.000 |
| NBA_F2_steam_all | 316 | 0.543 | 0.496 | 0.487 | -5.6pp | -0.8pp | -13.5% | 1.000 |
| NHL_F1_steam_all | 11 | 0.543 | 0.502 | 0.455 | -8.8pp | -4.7pp | -19.2% | — |
| NHL_F1_lineup_goalie_all | 1,925 | 0.513 | 0.496 | 0.487 | -2.6pp | -0.9pp | -8.7% | 1.000 |
| NHL_F1_lineup_goalie_plow>=0.60 | 5 | 0.613 | 0.700 | 0.800 | +18.7pp | +10.0pp | +26.4% | — |
| NHL_F2_steam_all | 67 | 0.516 | 0.499 | 0.448 | -6.8pp | -5.1pp | -16.4% | 1.000 |
| NHL_F2_lineup_goalie_all | 2,165 | 0.515 | 0.495 | 0.479 | -3.6pp | -1.6pp | -10.4% | 1.000 |
| NHL_F2_lineup_goalie_plow>=0.60 | 40 | 0.586 | 0.656 | 0.525 | -6.1pp | -13.1pp | -13.4% | 1.000 |
| NHL_F3_steam_all | 125 | 0.538 | 0.520 | 0.536 | -0.2pp | +1.6pp | -4.0% | 1.000 |
| NHL_F3_steam_plow>=0.60 | 20 | 0.586 | 0.628 | 0.750 | +16.4pp | +12.2pp | +23.8% | — |
| NHL_F3_lineup_goalie_all | 2,439 | 0.515 | 0.491 | 0.476 | -3.9pp | -1.5pp | -11.0% | 1.000 |
| NHL_F3_lineup_goalie_plow>=0.60 | 236 | 0.568 | 0.635 | 0.504 | -6.4pp | -13.0pp | -14.3% | 1.000 |
| NFL_F1_steam_all | 17 | 0.520 | 0.511 | 0.294 | -22.6pp | -21.7pp | -45.5% | — |
| NFL_F2_steam_all | 366 | 0.531 | 0.497 | 0.489 | -4.2pp | -0.8pp | -11.3% | 1.000 |

## 4. Empirical hit-rate ceiling inside 35–65c asks

Pooled F1+F2 test band (all sports, n=154,170): mean ask 0.527, mean model_p 0.498, realized hit 0.494, realized-ask -3.4pp, realized-model_p -0.5pp, taker ROI -9.8%, maker ROI -8.2%.

### Pooled F1+F2 p_low deciles

| Decile | p_low range | n | mean ask | mean model_p | hit | CP95 hit | hit-ask | hit-model | ROI taker | ROI maker |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| D1 | 0.000–0.443 | 15,451 | 0.490 | 0.417 | 0.437 | [0.429, 0.445] | -5.3pp | +1.9pp | -14.4% | -12.7% |
| D2 | 0.444–0.458 | 16,993 | 0.516 | 0.456 | 0.470 | [0.462, 0.477] | -4.7pp | +1.3pp | -12.5% | -10.8% |
| D3 | 0.460–0.468 | 14,692 | 0.524 | 0.468 | 0.472 | [0.464, 0.480] | -5.3pp | +0.4pp | -13.4% | -11.8% |
| D4 | 0.469–0.489 | 14,566 | 0.531 | 0.486 | 0.479 | [0.470, 0.487] | -5.2pp | -0.8pp | -13.1% | -11.5% |
| D5 | 0.490–0.496 | 15,874 | 0.526 | 0.496 | 0.494 | [0.487, 0.502] | -3.2pp | -0.2pp | -9.5% | -7.8% |
| D6 | 0.496–0.504 | 15,357 | 0.534 | 0.503 | 0.503 | [0.495, 0.511] | -3.1pp | +0.0pp | -9.2% | -7.5% |
| D7 | 0.504–0.512 | 16,469 | 0.526 | 0.512 | 0.501 | [0.493, 0.508] | -2.5pp | -1.1pp | -8.3% | -6.6% |
| D8 | 0.512–0.532 | 14,149 | 0.536 | 0.530 | 0.523 | [0.515, 0.531] | -1.3pp | -0.7pp | -6.0% | -4.3% |
| D9 | 0.533–0.549 | 17,475 | 0.539 | 0.544 | 0.519 | [0.511, 0.526] | -2.0pp | -2.6pp | -7.2% | -5.5% |
| D10 | 0.550–0.844 | 13,144 | 0.556 | 0.582 | 0.546 | [0.538, 0.555] | -1.0pp | -3.5pp | -5.1% | -3.5% |

### Pooled F1+F2 model_p deciles

| Decile | model_p range | n | mean ask | mean model_p | hit | CP95 hit | hit-ask | hit-model | ROI taker |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| D1 | 0.147–0.447 | 15,796 | 0.490 | 0.418 | 0.435 | [0.427, 0.443] | -5.5pp | +1.7pp | -14.7% |
| D2 | 0.448–0.460 | 15,248 | 0.519 | 0.455 | 0.472 | [0.464, 0.480] | -4.7pp | +1.7pp | -12.4% |
| D3 | 0.461–0.477 | 15,921 | 0.524 | 0.468 | 0.470 | [0.463, 0.478] | -5.3pp | +0.2pp | -13.5% |
| D4 | 0.477–0.492 | 16,313 | 0.528 | 0.486 | 0.485 | [0.477, 0.493] | -4.3pp | -0.1pp | -11.5% |
| D5 | 0.493–0.499 | 14,713 | 0.527 | 0.497 | 0.496 | [0.488, 0.504] | -3.1pp | -0.1pp | -9.3% |
| D6 | 0.499–0.506 | 15,094 | 0.531 | 0.503 | 0.494 | [0.486, 0.502] | -3.7pp | -0.9pp | -10.3% |
| D7 | 0.506–0.514 | 15,490 | 0.527 | 0.512 | 0.503 | [0.495, 0.511] | -2.4pp | -0.9pp | -8.1% |
| D8 | 0.515–0.538 | 17,658 | 0.536 | 0.531 | 0.523 | [0.516, 0.530] | -1.3pp | -0.7pp | -6.0% |
| D9 | 0.538–0.552 | 13,897 | 0.541 | 0.545 | 0.522 | [0.514, 0.530] | -1.9pp | -2.3pp | -7.0% |
| D10 | 0.552–0.853 | 14,040 | 0.554 | 0.580 | 0.540 | [0.532, 0.548] | -1.4pp | -4.0pp | -6.0% |

### Blaine's core question

- **Does a true >=80% or >=90% realized hit-rate cell exist inside 35–65c asks?** **No.** Among all tested cells with n>=30, `cells with realized hit >=80% = 0`; with Clopper-Pearson lower bound >=80% = 0; >=90% = 0; with CP lower bound >=90% = 0. The highest realized hit rate among multiplicity-tested cells is **NHL_F1_plow_decile_9: 59.0%** (n=307, CP95 53.2–64.5%).
- **Best CP lower bound cell:** NBA_F2_plow_decile_10 — n=4,382, hit 0.563, CP95 lower 0.548, mean ask 0.564, hit-ask -0.1pp, ROI taker -3.6%.
- **Mechanism:** none found. Every trigger and every p_low/model_p decile sits at or below the ask after fees; model_p is slightly overconfident at the top deciles (hit-model_p -3.5 to -4.0pp pooled). After removing the two leakage features, no >=80% realized cell remained; the uncalibrated raw NFL model was strongly overconfident out of sample (n=84 selected, hit 29.8% vs model 68.0%, ROI -45.8%).
- **Bets/week:** the best-measured cells have volume 2.5–177 bets/week, but none has a lower CI above breakeven.
- **Optimal $1 → $1M compounding rule:** **none; optimal stake is $0.** The best CP lower bound (0.548) is below the price+fee breakeven (0.584); full and quarter Kelly fractions are 0. No verified cell clears fees/closing lines, so no compounding path is supportable.

### Best realized-hit and best CP-lower-bound cells (n>=30)

| Cell | n | ask | model_p | hit | CP95 hit | hit-ask | ROI taker |
|---|---:|---:|---:|---:|---|---:|---:|
| NHL_F1_plow_decile_9 | 307 | 0.568 | 0.597 | 0.590 | [0.532, 0.645] | +2.2pp | +0.3% |
| NFL_F2_plow_decile_10 | 480 | 0.533 | 0.628 | 0.569 | [0.523, 0.614] | +3.6pp | +2.9% |
| NBA_F2_plow_decile_10 | 4,382 | 0.564 | 0.574 | 0.563 | [0.548, 0.578] | -0.1pp | -3.6% |
| NHL_F3_plow_decile_9 | 353 | 0.561 | 0.559 | 0.561 | [0.507, 0.613] | -0.0pp | -3.5% |
| pooled_F1F2_NBA_p_low_decile_10 | 8,940 | 0.562 | 0.569 | 0.555 | [0.545, 0.565] | -0.7pp | -4.6% |
| NBA_F1_plow_decile_10 | 4,170 | 0.560 | 0.564 | 0.552 | [0.537, 0.567] | -0.8pp | -4.8% |
| NHL_F1_trigger_plow>=0.55 | 95 | 0.565 | 0.600 | 0.547 | [0.442, 0.650] | -1.8pp | -6.4% |
| pooled_F1F2_p_low_decile_10 | 13,144 | 0.556 | 0.582 | 0.546 | [0.538, 0.555] | -1.0pp | -5.1% |
| pooled_F1F2_NHL_p_low_decile_10 | 956 | 0.558 | 0.600 | 0.544 | [0.512, 0.576] | -1.4pp | -5.9% |
| NFL_F2_trigger_plow>=0.5 | 131 | 0.548 | 0.527 | 0.542 | [0.453, 0.629] | -0.6pp | -4.6% |

## 5. Multiplicity and gate

- Multiplicity family: 89 tested cells (selector + trigger + decile, n>=30). Minimum BH q for ROI>0 = 1.000; minimum Holm p = 1.000.
- Positive ROI with BH q<=0.05 survivors: 0; positive realized-ask with BH q<=0.05 survivors: 0.
- Detector vs Naive separation: not significant. Calibrated naive thresholds select 0 rows in most folds (NBA F1/F2, NHL F1, NFL F1/F2 at 0.80); detector cells are sparse (NBA 65/115 at p_low>=0.50; NHL 654/994/1190 at p_low>=0.50) and all have negative ROI.
- Gate: **EDGE** = False (no detector cell positive in both F1/F2 with date-CI>0, BH q<=0.05, and forward non-negative); **DEPLOYABLE FIX** = no significant trigger-vs-naive separation. **NO EDGE** applies.

## 6. Dec 2026 real-ask forward sanity check (zero refit)

Source: `ess003_forward_realask_S1_under_all_props.csv`, band n=152. Injury/Out game trigger rows: 86. `p_low` is a frozen historical F2 Venn-Abers map applied to forward `model_p`.

| Cell | n | mean ask | mean model_p | mean p_low | hit | hit-ask | hit-model | ROI taker |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| fwd_dec2026_all_band | 152 | 0.599 | 0.622 | 0.608 | 0.651 | +5.2pp | +2.9pp | +5.1% |
| fwd_dec2026_trigger_plow>=0.5 | 81 | 0.605 | 0.623 | 0.616 | 0.593 | -1.2pp | -3.1pp | -5.2% |
| fwd_dec2026_trigger_plow>=0.55 | 57 | 0.625 | 0.641 | 0.655 | 0.596 | -2.8pp | -4.4pp | -7.5% |
| fwd_dec2026_trigger_plow>=0.6 | 57 | 0.625 | 0.641 | 0.655 | 0.596 | -2.8pp | -4.4pp | -7.5% |
| fwd_dec2026_trigger_plow>=0.65 | 57 | 0.625 | 0.641 | 0.655 | 0.596 | -2.8pp | -4.4pp | -7.5% |
| fwd_dec2026_injury_trigger_all | 86 | 0.594 | 0.614 | 0.606 | 0.593 | -0.1pp | -2.1pp | -3.5% |

Per-stat fbq053 forward band corroboration:

| File | n | mean ask | mean model_p | hit | hit-ask | hit-model |
|---|---:|---:|---:|---:|---:|---:|
| fbq053_evalfwd_dec_NBA_pts_all.csv | 56 | 0.598 | 0.638 | 0.536 | -6.2pp | -10.2pp |
| fbq053_evalfwd_dec_NBA_ast_all.csv | 81 | 0.595 | 0.612 | 0.691 | +9.6pp | +8.0pp |
| fbq053_evalfwd_dec_NBA_reb_all.csv | 50 | 0.593 | 0.609 | 0.600 | +0.7pp | -0.9pp |
| fbq053_evalfwd_dec_NBA_tpm_all.csv | 48 | 0.621 | 0.634 | 0.729 | +10.8pp | +9.5pp |
| fbq053_evalfwd_dec_NHL_points_all.csv | 29 | 0.580 | 0.655 | 0.655 | +7.6pp | +0.1pp |

The all-band forward cohort is slightly positive (+5.2pp vs ask), but the information-triggered detector is negative in every threshold cell (hit 59.3% vs ask 60.5%, ROI -5.2%); the injury-trigger subset alone is -0.1pp vs ask and -3.5% ROI. Forward check is not non-negative for the detector.

## 7. Artifacts

- `fbq348_unified_hidden_lock_ceiling_audit.py` — full reproducible script (read-only inputs).
- `fbq348_unified_hidden_lock_ceiling_audit.json` — all metrics, CIs, multiplicity tests, forward cells.
- `fbq348_unified_hidden_lock_ceiling_audit.md` — this report.
- `MASTER_FINDINGS.md` — 5-line verified summary appended.
