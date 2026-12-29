# FBQ-344 — Hidden Lock Detector #1: Stale Kalshi Ask (35–65c) vs Live Sharp-Book Steam & News Lag

**Verdict: NO EDGE**  
Generated: 2026-12-23T10:41:48  
Band: ask in [0.35, 0.65]. One row per line side. Read-only inputs only. Bootstrap B=1000 date- and game-clustered.  
EDGE=False, DEPLOYABLE_FIX=False

## 1. What was tested and data limits

- **Hypothesis:** A 35–65c ask can be a high-hit-rate hidden lock only when a sharp book (BetonlineAG/FanDuel in `odds_hist.db`; no Pinnacle/Circa rows exist) makes a verified vig-free move (steam) while the lagging ask/soft book has not yet repriced. Raw `model_p - ask >= +15pp` without steam is the negative control.
- **Sharp steam:** consecutive snapshot pairs per leg/book; vig-free over probability change `|delta| >= {8,12,18,25}pp`. Primary lag = minutes from the steam snapshot to tip (time the ask had to reprice); sensitivity lag = snapshot interval `dt`. `stale_soft` requires the non-sharp book composite to absorb < 50% of the sharp move at the steam snapshot.
- **Historical asks:** sportsbook-implied ask proxies from `fs_nba_base.parquet` (NBA), `fs_nhl_contracts_features.parquet` (NHL), `fs_nfl_contracts_features.parquet` (NFL), because per-leg Kalshi asks are not available historically. Zero-refit Dec 2026 check uses real Kalshi asks from `fs_parlay_forward_legs.parquet`.
- **Liquidity guard:** `ask - fair_side <= 0.05` (sensitivity row counts for <=0.06 reported in JSON). True bid-ask spread is unavailable in historical inputs.
- **DNP scalar settlement:** excluded rows with minutes <= 0 / missing actual for NBA; NHL/NFL/forward files carry no DNP flag so this exclusion could only be enforced semi-automatically. Push rows (`actual == line`) excluded.
- **Folds:** zero gid overlap, Nov 28–29 excluded. F1/F2/F3 as defined per sport; NBA has no F3 rows in the historical files, NFL has no 2026-27 rows.

### Data limits (critical)

- `odds_hist.db` has only ~19,295 multi-snapshot sharp leg pairs total; only 428 deduplicated |delta|>=8pp steam events (233 with `stale_soft`). The matched 35–65c panel is therefore small and some lag buckets are empty.
- Snapshot spacing clusters at ~5m, ~10m, ~6h, ~12h, ~18h. There are no snapshots in the 15–60m snapshot-interval bucket; lead-to-tip buckets do populate 15–60m (mostly ~19m leads).
- Forward Dec 2026 real asks have no sharp snapshot timestamps (odds_hist ends 2026-10-21), so the steam trigger cannot be scored forward; only band baseline and the negative control are scored forward.

## 2. Steam event inventory

- Deduplicated steam events (leg+dir): **428**, stale_soft: **233**; by sport {'basketball_nba': 155, 'icehockey_nhl': 154, 'americanfootball_nfl': 119}; by book {'betonlineag': 228, 'fanduel': 200}.

### Fold / panel diagnostics

| Sport | Fold | Train lines | Test lines | Band rows | sp<=0.05 | sp<=0.06 | Final rows | Steam any | Steam stale | gid overlap |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | F1 | 24582 | 25016 | 47419 | 47415 | 47418 | 47415 | 30 | 12 | 0 |
| NBA | F2 | 49598 | 23548 | 44836 | 44833 | 44836 | 44833 | 72 | 37 | 0 |
| NHL | F1 | 3981 | 3008 | 5230 | 5229 | 5230 | 5229 | 32 | 22 | 0 |
| NHL | F2 | 6989 | 3062 | 5237 | 5237 | 5237 | 5237 | 68 | 59 | 0 |
| NHL | F3 | 10051 | 4147 | 6450 | 6353 | 6448 | 6353 | 87 | 31 | 0 |
| NFL | F1 | 12629 | 13568 | 22994 | 22994 | 22994 | 22994 | 14 | 2 | 0 |
| NFL | F2 | 26197 | 14584 | 28454 | 28454 | 28454 | 28454 | 171 | 132 | 0 |

## 3. Baseline: all 35–65c ask rows in each fold

| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | ROI taker | ROI maker | date ROI CI | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| NBA_F1_all_band | 47415 | 0.528 | 0.498 | 0.493 | -3.5pp | -0.5pp | -9.9% | -8.3% | [-10.10, -9.79] | — |
| NBA_F2_all_band | 44833 | 0.528 | 0.497 | 0.494 | -3.4pp | -0.4pp | -9.9% | -8.2% | [-10.03, -9.69] | — |
| NHL_F1_all_band | 5229 | 0.515 | 0.492 | 0.485 | -3.0pp | -0.7pp | -9.3% | -7.6% | [-10.23, -8.47] | — |
| NHL_F2_all_band | 5237 | 0.514 | 0.492 | 0.479 | -3.5pp | -1.3pp | -10.3% | -8.5% | [-11.19, -9.29] | — |
| NHL_F3_all_band | 6353 | 0.514 | 0.489 | 0.478 | -3.6pp | -1.1pp | -10.5% | -8.8% | [-11.32, -9.98] | — |
| NFL_F1_all_band | 22994 | 0.527 | 0.498 | 0.493 | -3.4pp | -0.5pp | -9.9% | -8.2% | [-10.03, -9.72] | — |
| NFL_F2_all_band | 28454 | 0.530 | 0.499 | 0.497 | -3.3pp | -0.1pp | -9.6% | -7.9% | [-9.75, -9.50] | — |
| POOLED_F1_all_band | 75638 | 0.527 | 0.498 | 0.493 | -3.4pp | -0.5pp | -9.9% | -8.2% | [-10.02, -9.75] | — |
| POOLED_F2_all_band | 78524 | 0.528 | 0.497 | 0.494 | -3.4pp | -0.3pp | -9.8% | -8.1% | [-9.91, -9.68] | — |
| POOLED_F3_all_band | 6353 | 0.514 | 0.489 | 0.478 | -3.6pp | -1.1pp | -10.5% | -8.8% | [-11.32, -9.98] | — |
| POOLED_F1F2_all_band | 154162 | 0.527 | 0.497 | 0.493 | -3.4pp | -0.4pp | -9.8% | -8.2% | [-9.93, -9.76] | — |

## 4. Stale-ask steam cells (primary, `stale_soft`)

Lag buckets are minutes from the steam snapshot to tip. All rows report `mean(ask)`, `mean(model_p)`, `realized_hit_rate`, `realized - ask`, `realized - model_p`, post-fee taker/maker ROI, date-clustered ROI CI, and BH q.

| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | ROI taker | ROI maker | date ROI CI | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| POOLED_F1F2_stale_th8_all | 264 | 0.514 | 0.492 | 0.477 | -3.6pp | -1.5pp | -10.6% | -8.9% | [-23.06, +1.01] | 1 |
| POOLED_F1F2_stale_th12_all | 229 | 0.511 | 0.490 | 0.463 | -4.8pp | -2.7pp | -12.8% | -11.2% | [-26.04, -1.75] | 1 |
| POOLED_F2_stale_th8_all | 228 | 0.518 | 0.494 | 0.474 | -4.4pp | -2.0pp | -12.0% | -10.3% | [-25.57, -0.51] | 1 |
| POOLED_F2_stale_th12_all | 197 | 0.516 | 0.492 | 0.457 | -5.9pp | -3.5pp | -14.8% | -13.2% | [-27.47, -2.58] | 1 |
| POOLED_F1F2_stale_th8_lead_5-15m | 160 | 0.510 | 0.498 | 0.481 | -2.9pp | -1.7pp | -9.3% | -7.5% | [-28.76, +8.91] | 1 |
| POOLED_F1F2_stale_th12_lead_5-15m | 139 | 0.507 | 0.495 | 0.460 | -4.6pp | -3.4pp | -12.6% | -10.9% | [-31.63, +6.10] | 1 |
| POOLED_F2_stale_th8_lead_5-15m | 138 | 0.518 | 0.500 | 0.507 | -1.0pp | +0.8pp | -5.6% | -3.9% | [-26.56, +13.99] | 1 |
| POOLED_F1F2_stale_th18_all | 133 | 0.501 | 0.480 | 0.459 | -4.2pp | -2.1pp | -11.9% | -10.2% | [-27.81, +3.82] | 1 |
| NFL_F2_stale_th8_all | 132 | 0.522 | 0.494 | 0.485 | -3.7pp | -0.9pp | -10.5% | -8.8% | [-29.31, +5.38] | 1 |
| POOLED_F2_stale_th12_lead_5-15m | 121 | 0.515 | 0.497 | 0.488 | -2.8pp | -0.9pp | -8.9% | -7.2% | [-29.76, +9.89] | 1 |
| NFL_F2_stale_th12_all | 110 | 0.521 | 0.493 | 0.464 | -5.7pp | -3.0pp | -14.3% | -12.7% | [-34.60, +3.99] | 1 |
| POOLED_F2_stale_th18_all | 106 | 0.507 | 0.482 | 0.453 | -5.4pp | -2.9pp | -14.1% | -12.5% | [-29.99, +2.82] | 1 |
| POOLED_F1F2_stale_th8_lead_60-400m | 96 | 0.518 | 0.482 | 0.458 | -5.9pp | -2.4pp | -14.7% | -13.1% | [-33.72, +8.06] | 1 |
| POOLED_F2_stale_th8_lead_60-400m | 83 | 0.519 | 0.484 | 0.410 | -10.9pp | -7.5pp | -24.0% | -22.6% | [-43.42, -2.08] | 1 |
| POOLED_F1F2_stale_th12_lead_60-400m | 83 | 0.516 | 0.482 | 0.458 | -5.8pp | -2.4pp | -14.5% | -12.9% | [-37.42, +9.14] | 1 |
| POOLED_F1F2_stale_th18_lead_5-15m | 78 | 0.494 | 0.486 | 0.385 | -10.9pp | -10.1pp | -25.1% | -23.6% | [-45.77, -3.97] | 1 |
| NFL_F2_stale_th8_lead_5-15m | 70 | 0.522 | 0.498 | 0.514 | -0.7pp | +1.6pp | -5.0% | -3.3% | [-44.35, +26.35] | 1 |
| POOLED_F2_stale_th12_lead_60-400m | 70 | 0.517 | 0.484 | 0.400 | -11.7pp | -8.4pp | -25.5% | -24.1% | [-48.66, +1.81] | 1 |
| POOLED_F2_stale_th18_lead_5-15m | 63 | 0.506 | 0.489 | 0.429 | -7.8pp | -6.1pp | -18.6% | -17.0% | [-43.34, +3.53] | 1 |
| NFL_F2_stale_th8_lead_60-400m | 62 | 0.522 | 0.490 | 0.452 | -7.0pp | -3.8pp | -16.6% | -15.0% | [-37.97, +9.75] | 1 |
| NFL_F2_stale_th12_lead_5-15m | 60 | 0.521 | 0.494 | 0.483 | -3.8pp | -1.1pp | -10.6% | -8.9% | [-44.73, +22.81] | 1 |
| NHL_F2_stale_th8_all | 59 | 0.497 | 0.492 | 0.525 | +2.9pp | +3.3pp | +1.7% | +3.7% | [-19.83, +23.46] | 1 |
| NHL_F2_stale_th12_all | 56 | 0.496 | 0.491 | 0.500 | +0.4pp | +0.9pp | -3.0% | -1.1% | [-22.80, +18.19] | 1 |
| NFL_F2_stale_th12_lead_60-400m | 50 | 0.521 | 0.492 | 0.440 | -8.1pp | -5.2pp | -18.7% | -17.1% | [-47.11, +16.21] | 1 |
| POOLED_F1F2_stale_th18_lead_60-400m | 48 | 0.507 | 0.468 | 0.562 | +5.6pp | +9.4pp | +6.8% | +8.9% | [-24.41, +36.86] | 1 |
| NHL_F2_stale_th18_all | 43 | 0.488 | 0.479 | 0.488 | -0.0pp | +0.9pp | -4.0% | -2.0% | [-26.48, +17.27] | 1 |
| NHL_F2_stale_th8_lead_5-15m | 41 | 0.507 | 0.513 | 0.585 | +7.9pp | +7.3pp | +11.2% | +13.3% | [-17.17, +40.28] | 1 |
| NHL_F2_stale_th12_lead_5-15m | 39 | 0.505 | 0.510 | 0.564 | +5.9pp | +5.4pp | +7.4% | +9.4% | [-18.33, +36.99] | 1 |
| NFL_F2_stale_th18_all | 39 | 0.509 | 0.483 | 0.513 | +0.4pp | +2.9pp | -3.1% | -1.2% | [-30.91, +32.05] | 1 |
| NBA_F2_stale_th8_all | 37 | 0.540 | 0.494 | 0.351 | -18.9pp | -14.3pp | -37.3% | -36.1% | [-63.68, -15.74] | 1 |
| POOLED_F2_stale_th18_lead_60-400m | 37 | 0.506 | 0.469 | 0.486 | -2.0pp | +1.7pp | -7.6% | -5.8% | [-46.00, +27.55] | 1 |
| POOLED_F1_stale_th8_all | 36 | 0.485 | 0.481 | 0.500 | +1.5pp | +1.9pp | -1.1% | +0.9% | [-38.06, +37.91] | 1 |
| POOLED_F1_stale_th12_all | 32 | 0.479 | 0.477 | 0.500 | +2.1pp | +2.3pp | +0.1% | +2.2% | [-44.00, +39.67] | 1 |
| NBA_F2_stale_th12_all | 31 | 0.537 | 0.492 | 0.355 | -18.2pp | -13.7pp | -36.3% | -35.1% | [-62.69, -15.45] | 1 |
| NHL_F3_stale_th8_all | 31 | 0.533 | 0.492 | 0.419 | -11.3pp | -7.2pp | -24.1% | -22.7% | [-55.34, +18.67] | 1 |
| NHL_F3_stale_th12_all | 31 | 0.533 | 0.492 | 0.419 | -11.3pp | -7.2pp | -24.1% | -22.7% | [-55.34, +18.67] | 1 |
| POOLED_F3_stale_th8_all | 31 | 0.533 | 0.492 | 0.419 | -11.3pp | -7.2pp | -24.1% | -22.7% | [-55.34, +18.67] | 1 |
| POOLED_F3_stale_th12_all | 31 | 0.533 | 0.492 | 0.419 | -11.3pp | -7.2pp | -24.1% | -22.7% | [-55.34, +18.67] | 1 |
| NHL_F3_stale_th8_lead_5-15m | 28 | 0.530 | 0.494 | 0.429 | -10.1pp | -6.6pp | -22.1% | -20.6% | [-52.70, +21.20] | 1 |
| NHL_F3_stale_th12_lead_5-15m | 28 | 0.530 | 0.494 | 0.429 | -10.1pp | -6.6pp | -22.1% | -20.6% | [-52.70, +21.20] | 1 |
| POOLED_F3_stale_th8_lead_5-15m | 28 | 0.530 | 0.494 | 0.429 | -10.1pp | -6.6pp | -22.1% | -20.6% | [-52.70, +21.20] | 1 |
| POOLED_F3_stale_th12_lead_5-15m | 28 | 0.530 | 0.494 | 0.429 | -10.1pp | -6.6pp | -22.1% | -20.6% | [-52.70, +21.20] | 1 |
| NBA_F2_stale_th8_lead_5-15m | 27 | 0.524 | 0.485 | 0.370 | -15.3pp | -11.4pp | -31.9% | -30.6% | [-61.64, -7.10] | 1 |
| POOLED_F1_stale_th18_all | 27 | 0.474 | 0.470 | 0.481 | +0.7pp | +1.1pp | -2.6% | -0.6% | [-47.23, +42.39] | 1 |
| NHL_F2_stale_th18_lead_5-15m | 26 | 0.499 | 0.501 | 0.577 | +7.8pp | +7.6pp | +11.3% | +13.4% | [-20.15, +42.26] | 1 |
| NBA_F2_stale_th18_all | 24 | 0.538 | 0.486 | 0.292 | -24.6pp | -19.5pp | -47.7% | -46.8% | [-81.55, -20.89] | 1 |
| NBA_F2_stale_th12_lead_5-15m | 22 | 0.518 | 0.481 | 0.364 | -15.4pp | -11.8pp | -32.4% | -31.1% | [-62.25, -5.93] | 1 |
| NHL_F1_stale_th8_all | 22 | 0.468 | 0.462 | 0.455 | -1.4pp | -0.8pp | -6.9% | -5.0% | [-58.54, +46.40] | 1 |
| NHL_F1_stale_th12_all | 22 | 0.468 | 0.462 | 0.455 | -1.4pp | -0.8pp | -6.9% | -5.0% | [-58.54, +46.40] | 1 |
| NFL_F2_stale_th18_lead_5-15m | 22 | 0.512 | 0.491 | 0.364 | -14.8pp | -12.7pp | -31.6% | -30.3% | [-75.62, +18.77] | 1 |
| POOLED_F1_stale_th8_lead_5-15m | 22 | 0.466 | 0.487 | 0.318 | -14.7pp | -16.9pp | -34.5% | -33.1% | [-71.06, +10.65] | 1 |
| NHL_F1_stale_th18_all | 21 | 0.463 | 0.461 | 0.429 | -3.5pp | -3.3pp | -11.3% | -9.4% | [-65.18, +47.49] | 1 |
| NHL_F3_stale_th18_all | 19 | 0.535 | 0.476 | 0.421 | -11.4pp | -5.5pp | -24.1% | -22.7% | [-71.39, +31.19] | 1 |
| POOLED_F3_stale_th18_all | 19 | 0.535 | 0.476 | 0.421 | -11.4pp | -5.5pp | -24.1% | -22.7% | [-71.39, +31.19] | 1 |
| POOLED_F1_stale_th12_lead_5-15m | 18 | 0.450 | 0.481 | 0.278 | -17.3pp | -20.3pp | -41.0% | -39.7% | [-79.06, +4.95] | 1 |
| NFL_F2_stale_th18_lead_60-400m | 17 | 0.505 | 0.474 | 0.706 | +20.0pp | +23.2pp | +34.3% | +37.0% | [-11.46, +84.97] | 1 |
| NHL_F3_stale_th18_lead_5-15m | 16 | 0.530 | 0.478 | 0.438 | -9.3pp | -4.0pp | -20.5% | -19.0% | [-77.40, +33.47] | 1 |
| POOLED_F3_stale_th18_lead_5-15m | 16 | 0.530 | 0.478 | 0.438 | -9.3pp | -4.0pp | -20.5% | -19.0% | [-77.40, +33.47] | 1 |
| NBA_F2_stale_th18_lead_5-15m | 15 | 0.511 | 0.467 | 0.267 | -24.5pp | -20.1pp | -49.8% | -48.8% | [-86.29, -11.76] | 1 |
| POOLED_F1_stale_th18_lead_5-15m | 15 | 0.440 | 0.472 | 0.200 | -24.0pp | -27.2pp | -56.5% | -55.6% | [-88.43, -10.41] | 1 |
| POOLED_F1F2_stale_th25_all | 14 | 0.409 | 0.460 | 0.357 | -5.2pp | -10.2pp | -16.8% | -14.8% | [-62.87, +43.78] | 1 |
| NHL_F2_stale_th8_lead_60-400m | 13 | 0.472 | 0.442 | 0.308 | -16.5pp | -13.4pp | -37.5% | -36.2% | [-100.00, +27.96] | 1 |
| NHL_F2_stale_th12_lead_60-400m | 13 | 0.472 | 0.442 | 0.308 | -16.5pp | -13.4pp | -37.5% | -36.2% | [-100.00, +27.96] | 1 |
| NHL_F2_stale_th18_lead_60-400m | 13 | 0.472 | 0.442 | 0.308 | -16.5pp | -13.4pp | -37.5% | -36.2% | [-100.00, +27.96] | 1 |
| POOLED_F1_stale_th8_lead_60-400m | 13 | 0.509 | 0.469 | 0.769 | +26.0pp | +30.0pp | +45.5% | +48.3% | [-4.18, +82.62] | 1 |
| POOLED_F1_stale_th12_lead_60-400m | 13 | 0.509 | 0.469 | 0.769 | +26.0pp | +30.0pp | +45.5% | +48.3% | [-4.18, +82.62] | 1 |
| NBA_F1_stale_th8_all | 12 | 0.513 | 0.505 | 0.667 | +15.3pp | +16.2pp | +25.0% | +27.4% | [-27.26, +64.41] | 1 |
| NHL_F1_stale_th8_lead_5-15m | 12 | 0.448 | 0.463 | 0.167 | -28.1pp | -29.7pp | -64.4% | -63.6% | [-100.00, -15.27] | 1 |
| NHL_F1_stale_th12_lead_5-15m | 12 | 0.448 | 0.463 | 0.167 | -28.1pp | -29.7pp | -64.4% | -63.6% | [-100.00, -15.27] | 1 |
| NHL_F1_stale_th18_lead_5-15m | 12 | 0.448 | 0.463 | 0.167 | -28.1pp | -29.7pp | -64.4% | -63.6% | [-100.00, -15.27] | 1 |
| POOLED_F1_stale_th18_lead_60-400m | 11 | 0.508 | 0.466 | 0.818 | +31.1pp | +35.2pp | +55.1% | +58.1% | [+6.03, +91.46] | 1 |
| NBA_F1_stale_th12_all | 10 | 0.503 | 0.509 | 0.600 | +9.7pp | +9.1pp | +14.7% | +16.9% | [-37.97, +59.16] | 1 |
| NHL_F1_stale_th8_lead_60-400m | 10 | 0.493 | 0.461 | 0.800 | +30.7pp | +33.9pp | +55.9% | +59.0% | [-4.82, +97.94] | 1 |
| NHL_F1_stale_th12_lead_60-400m | 10 | 0.493 | 0.461 | 0.800 | +30.7pp | +33.9pp | +55.9% | +59.0% | [-4.82, +97.94] | 1 |
| POOLED_F1F2_stale_th25_lead_5-15m | 10 | 0.392 | 0.445 | 0.300 | -9.2pp | -14.5pp | -27.2% | -25.4% | [-76.43, +42.70] | 1 |
| NHL_F1_stale_th18_lead_60-400m | 9 | 0.484 | 0.458 | 0.778 | +29.4pp | +31.9pp | +54.4% | +57.5% | [-12.83, +99.68] | 1 |
| NBA_F1_stale_th8_lead_5-15m | 8 | 0.483 | 0.509 | 0.625 | +14.2pp | +11.6pp | +24.3% | +26.8% | [-44.06, +79.54] | 1 |
| NBA_F2_stale_th8_lead_60-400m | 8 | 0.575 | 0.512 | 0.250 | -32.5pp | -26.2pp | -58.0% | -57.2% | [-100.00, -19.15] | 1 |
| POOLED_F2_stale_th25_all | 8 | 0.388 | 0.446 | 0.375 | -1.3pp | -7.1pp | -8.0% | -5.7% | [-75.47, +102.60] | 1 |
| POOLED_F1F2_stale_th8_lead_15-60m | 8 | 0.532 | 0.484 | 0.625 | +9.3pp | +14.1pp | +13.3% | +15.4% | [-46.58, +62.21] | 1 |
| NBA_F2_stale_th12_lead_60-400m | 7 | 0.572 | 0.508 | 0.286 | -28.6pp | -22.2pp | -51.7% | -50.9% | [-100.00, -8.83] | 1 |
| NBA_F2_stale_th18_lead_60-400m | 7 | 0.572 | 0.508 | 0.286 | -28.6pp | -22.2pp | -51.7% | -50.9% | [-100.00, -8.83] | 1 |
| POOLED_F2_stale_th8_lead_15-60m | 7 | 0.520 | 0.482 | 0.571 | +5.2pp | +8.9pp | +5.8% | +7.8% | [-67.22, +62.95] | 1 |
| POOLED_F1F2_stale_th12_lead_15-60m | 7 | 0.538 | 0.491 | 0.571 | +3.3pp | +8.0pp | +2.4% | +4.3% | [-65.07, +47.56] | 1 |
| POOLED_F1F2_stale_th18_lead_15-60m | 7 | 0.538 | 0.491 | 0.571 | +3.3pp | +8.0pp | +2.4% | +4.3% | [-65.07, +47.56] | 1 |
| NBA_F1_stale_th12_lead_5-15m | 6 | 0.456 | 0.517 | 0.500 | +4.4pp | -1.7pp | +5.0% | +7.3% | [-65.07, +74.26] | 1 |
| NBA_F1_stale_th18_all | 6 | 0.513 | 0.503 | 0.667 | +15.4pp | +16.4pp | +25.1% | +27.5% | [-57.43, +70.71] | 1 |
| POOLED_F1_stale_th25_all | 6 | 0.438 | 0.477 | 0.333 | -10.5pp | -14.4pp | -27.2% | -25.6% | [-100.00, +77.71] | 1 |
| POOLED_F2_stale_th12_lead_15-60m | 6 | 0.525 | 0.490 | 0.500 | -2.5pp | +1.0pp | -8.3% | -6.6% | [-100.00, +38.97] | 1 |
| POOLED_F2_stale_th18_lead_15-60m | 6 | 0.525 | 0.490 | 0.500 | -2.5pp | +1.0pp | -8.3% | -6.6% | [-100.00, +38.97] | 1 |
| POOLED_F2_stale_th25_lead_5-15m | 6 | 0.389 | 0.436 | 0.333 | -5.5pp | -10.2pp | -18.4% | -16.4% | [-100.00, +96.37] | 1 |
| NHL_F1_stale_th25_all | 5 | 0.453 | 0.475 | 0.400 | -5.3pp | -7.5pp | -15.4% | -13.6% | [-100.00, +138.10] | 1 |
| NHL_F2_stale_th8_lead_15-60m | 5 | 0.478 | 0.454 | 0.600 | +12.2pp | +14.6pp | +20.4% | +22.9% | [-100.00, +96.93] | 1 |

_Additional stale-steam cells with 1 <= n < 5: 45 (full metrics in JSON; not tested for multiplicity)._

## 5. All-steam sensitivity (does not require stale_soft)

| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | ROI taker | ROI maker | date ROI CI | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| POOLED_F1F2_allsteam_th8_all | 387 | 0.524 | 0.495 | 0.473 | -5.2pp | -2.2pp | -13.1% | -11.5% | [-22.69, -4.49] | 1 |
| POOLED_F2_allsteam_th8_all | 311 | 0.524 | 0.495 | 0.482 | -4.2pp | -1.3pp | -11.4% | -9.7% | [-22.18, -1.87] | 1 |
| POOLED_F1F2_allsteam_th12_all | 310 | 0.519 | 0.492 | 0.468 | -5.1pp | -2.5pp | -13.2% | -11.5% | [-23.21, -3.19] | 1 |
| POOLED_F2_allsteam_th12_all | 251 | 0.520 | 0.493 | 0.474 | -4.6pp | -1.9pp | -12.1% | -10.5% | [-23.00, -1.77] | 1 |
| POOLED_F1F2_allsteam_th8_lead_5-15m | 235 | 0.527 | 0.501 | 0.506 | -2.0pp | +0.6pp | -7.3% | -5.6% | [-22.95, +8.07] | 1 |
| POOLED_F2_allsteam_th8_lead_5-15m | 193 | 0.528 | 0.502 | 0.539 | +1.0pp | +3.7pp | -1.8% | +0.1% | [-17.49, +13.41] | 1 |
| POOLED_F1F2_allsteam_th12_lead_5-15m | 188 | 0.520 | 0.498 | 0.479 | -4.2pp | -1.9pp | -11.4% | -9.7% | [-29.24, +3.88] | 1 |
| POOLED_F1F2_allsteam_th18_all | 174 | 0.506 | 0.483 | 0.454 | -5.2pp | -2.9pp | -13.7% | -12.1% | [-25.70, -1.80] | 1 |
| NFL_F2_allsteam_th8_all | 171 | 0.524 | 0.494 | 0.468 | -5.6pp | -2.6pp | -14.0% | -12.4% | [-28.88, +0.89] | 1 |
| POOLED_F2_allsteam_th12_lead_5-15m | 157 | 0.524 | 0.499 | 0.516 | -0.8pp | +1.7pp | -5.1% | -3.3% | [-23.01, +12.18] | 1 |
| POOLED_F1F2_allsteam_th8_lead_60-400m | 141 | 0.520 | 0.484 | 0.404 | -11.6pp | -8.0pp | -25.1% | -23.7% | [-39.32, -9.14] | 1 |
| NFL_F2_allsteam_th12_all | 134 | 0.521 | 0.492 | 0.470 | -5.1pp | -2.2pp | -13.2% | -11.5% | [-28.80, +3.35] | 1 |
| POOLED_F2_allsteam_th18_all | 129 | 0.507 | 0.483 | 0.465 | -4.2pp | -1.8pp | -11.8% | -10.1% | [-25.03, +2.30] | 1 |
| POOLED_F1F2_allsteam_th12_lead_60-400m | 114 | 0.514 | 0.482 | 0.439 | -7.6pp | -4.4pp | -17.9% | -16.4% | [-37.02, +3.70] | 1 |
| POOLED_F2_allsteam_th8_lead_60-400m | 110 | 0.517 | 0.485 | 0.373 | -14.4pp | -11.2pp | -30.6% | -29.3% | [-46.59, -14.17] | 1 |
| POOLED_F1F2_allsteam_th18_lead_5-15m | 97 | 0.506 | 0.490 | 0.402 | -10.4pp | -8.8pp | -23.6% | -22.1% | [-43.95, -3.12] | 1 |
| NFL_F2_allsteam_th8_lead_5-15m | 93 | 0.523 | 0.499 | 0.516 | -0.6pp | +1.7pp | -4.9% | -3.1% | [-36.06, +23.88] | 1 |
| POOLED_F2_allsteam_th12_lead_60-400m | 88 | 0.512 | 0.484 | 0.398 | -11.4pp | -8.6pp | -25.2% | -23.8% | [-46.82, -4.18] | 1 |
| NHL_F3_allsteam_th8_all | 87 | 0.542 | 0.507 | 0.414 | -12.9pp | -9.4pp | -26.4% | -25.1% | [-44.41, -9.34] | 1 |
| POOLED_F3_allsteam_th8_all | 87 | 0.542 | 0.507 | 0.414 | -12.9pp | -9.4pp | -26.4% | -25.1% | [-44.41, -9.34] | 1 |
| NFL_F2_allsteam_th8_lead_60-400m | 78 | 0.525 | 0.488 | 0.410 | -11.5pp | -7.8pp | -24.8% | -23.4% | [-41.30, -6.44] | 1 |
| NFL_F2_allsteam_th12_lead_5-15m | 76 | 0.521 | 0.493 | 0.487 | -3.4pp | -0.6pp | -9.9% | -8.2% | [-42.19, +19.92] | 1 |
| POOLED_F1_allsteam_th8_all | 76 | 0.524 | 0.491 | 0.434 | -9.0pp | -5.7pp | -20.3% | -18.8% | [-39.27, +0.73] | 1 |
| POOLED_F2_allsteam_th18_lead_5-15m | 74 | 0.513 | 0.492 | 0.473 | -4.0pp | -1.9pp | -11.3% | -9.6% | [-31.61, +9.98] | 1 |
| NHL_F3_allsteam_th12_all | 73 | 0.537 | 0.504 | 0.384 | -15.4pp | -12.1pp | -31.2% | -29.9% | [-52.52, -10.61] | 1 |
| POOLED_F3_allsteam_th12_all | 73 | 0.537 | 0.504 | 0.384 | -15.4pp | -12.1pp | -31.2% | -29.9% | [-52.52, -10.61] | 1 |
| NBA_F2_allsteam_th8_all | 72 | 0.555 | 0.500 | 0.472 | -8.3pp | -2.8pp | -17.9% | -16.5% | [-36.29, -0.12] | 1 |
| POOLED_F1F2_allsteam_th18_lead_60-400m | 69 | 0.502 | 0.470 | 0.507 | +0.5pp | +3.7pp | -2.8% | -0.9% | [-27.40, +21.30] | 1 |
| NHL_F2_allsteam_th8_all | 68 | 0.493 | 0.494 | 0.529 | +3.6pp | +3.6pp | +3.2% | +5.2% | [-15.31, +22.23] | 1 |
| NHL_F2_allsteam_th12_all | 65 | 0.492 | 0.492 | 0.508 | +1.6pp | +1.5pp | -0.9% | +1.1% | [-20.25, +20.11] | 1 |
| POOLED_F1_allsteam_th12_all | 59 | 0.515 | 0.488 | 0.441 | -7.5pp | -4.8pp | -17.7% | -16.1% | [-38.93, +7.50] | 1 |
| NFL_F2_allsteam_th12_lead_60-400m | 58 | 0.523 | 0.490 | 0.448 | -7.4pp | -4.2pp | -17.4% | -15.8% | [-41.54, +9.59] | 1 |
| NBA_F2_allsteam_th8_lead_5-15m | 54 | 0.557 | 0.496 | 0.537 | -2.0pp | +4.1pp | -6.9% | -5.3% | [-30.20, +15.90] | 1 |
| NBA_F2_allsteam_th12_all | 52 | 0.549 | 0.498 | 0.442 | -10.7pp | -5.6pp | -22.3% | -20.9% | [-42.27, -3.38] | 1 |
| NHL_F3_allsteam_th18_all | 51 | 0.539 | 0.499 | 0.392 | -14.6pp | -10.7pp | -29.8% | -28.5% | [-54.71, +1.68] | 1 |
| POOLED_F3_allsteam_th18_all | 51 | 0.539 | 0.499 | 0.392 | -14.6pp | -10.7pp | -29.8% | -28.5% | [-54.71, +1.68] | 1 |
| NHL_F2_allsteam_th18_all | 50 | 0.483 | 0.482 | 0.480 | -0.3pp | -0.2pp | -4.5% | -2.6% | [-21.41, +12.94] | 1 |
| POOLED_F2_allsteam_th18_lead_60-400m | 49 | 0.497 | 0.468 | 0.449 | -4.8pp | -1.9pp | -13.1% | -11.4% | [-44.84, +17.13] | 1 |
| NHL_F3_allsteam_th8_lead_60-400m | 47 | 0.558 | 0.510 | 0.404 | -15.4pp | -10.6pp | -30.1% | -28.9% | [-57.11, -8.85] | 1 |
| POOLED_F3_allsteam_th8_lead_60-400m | 47 | 0.558 | 0.510 | 0.404 | -15.4pp | -10.6pp | -30.1% | -28.9% | [-57.11, -8.85] | 1 |
| NHL_F2_allsteam_th8_lead_5-15m | 46 | 0.507 | 0.513 | 0.587 | +8.0pp | +7.4pp | +11.4% | +13.5% | [-14.59, +39.01] | 1 |
| POOLED_F1_allsteam_th18_all | 45 | 0.503 | 0.482 | 0.422 | -8.1pp | -6.0pp | -19.3% | -17.7% | [-48.73, +12.07] | 1 |
| NHL_F2_allsteam_th12_lead_5-15m | 44 | 0.506 | 0.511 | 0.568 | +6.2pp | +5.7pp | +8.0% | +10.1% | [-16.97, +34.81] | 1 |
| NFL_F2_allsteam_th18_all | 44 | 0.512 | 0.479 | 0.545 | +3.4pp | +6.6pp | +2.5% | +4.5% | [-21.32, +32.17] | 1 |
| POOLED_F1_allsteam_th8_lead_5-15m | 42 | 0.518 | 0.497 | 0.357 | -16.1pp | -14.0pp | -33.6% | -32.3% | [-56.60, -12.32] | 1 |
| NHL_F3_allsteam_th8_lead_5-15m | 40 | 0.524 | 0.504 | 0.425 | -9.9pp | -7.9pp | -21.9% | -20.4% | [-53.89, +11.79] | 1 |
| NHL_F3_allsteam_th12_lead_5-15m | 40 | 0.524 | 0.504 | 0.425 | -9.9pp | -7.9pp | -21.9% | -20.4% | [-53.89, +11.79] | 1 |
| POOLED_F3_allsteam_th8_lead_5-15m | 40 | 0.524 | 0.504 | 0.425 | -9.9pp | -7.9pp | -21.9% | -20.4% | [-53.89, +11.79] | 1 |
| POOLED_F3_allsteam_th12_lead_5-15m | 40 | 0.524 | 0.504 | 0.425 | -9.9pp | -7.9pp | -21.9% | -20.4% | [-53.89, +11.79] | 1 |
| NBA_F2_allsteam_th12_lead_5-15m | 37 | 0.551 | 0.495 | 0.514 | -3.8pp | +1.8pp | -10.1% | -8.5% | [-35.38, +14.43] | 1 |
| NBA_F2_allsteam_th18_all | 35 | 0.537 | 0.488 | 0.343 | -19.4pp | -14.5pp | -38.4% | -37.3% | [-61.52, -16.20] | 1 |
| NHL_F3_allsteam_th12_lead_60-400m | 33 | 0.554 | 0.505 | 0.333 | -22.1pp | -17.2pp | -41.9% | -40.9% | [-72.04, -14.38] | 1 |
| POOLED_F3_allsteam_th12_lead_60-400m | 33 | 0.554 | 0.505 | 0.333 | -22.1pp | -17.2pp | -41.9% | -40.9% | [-72.04, -14.38] | 1 |
| NHL_F1_allsteam_th8_all | 32 | 0.494 | 0.473 | 0.469 | -2.6pp | -0.4pp | -8.9% | -7.1% | [-40.90, +31.89] | 1 |
| POOLED_F1_allsteam_th8_lead_60-400m | 31 | 0.530 | 0.483 | 0.516 | -1.3pp | +3.3pp | -6.1% | -4.3% | [-40.62, +31.67] | 1 |
| POOLED_F1_allsteam_th12_lead_5-15m | 31 | 0.503 | 0.495 | 0.290 | -21.2pp | -20.5pp | -44.4% | -43.4% | [-74.94, -13.55] | 1 |
| NBA_F1_allsteam_th8_all | 30 | 0.558 | 0.506 | 0.467 | -9.1pp | -4.0pp | -19.2% | -17.8% | [-45.12, +6.57] | 1 |
| NHL_F1_allsteam_th12_all | 30 | 0.487 | 0.471 | 0.500 | +1.3pp | +2.9pp | -1.4% | +0.6% | [-34.26, +38.16] | 1 |
| NHL_F2_allsteam_th18_lead_5-15m | 29 | 0.497 | 0.503 | 0.552 | +5.5pp | +4.9pp | +6.7% | +8.8% | [-23.11, +36.51] | 1 |
| NHL_F1_allsteam_th18_all | 27 | 0.475 | 0.466 | 0.481 | +0.6pp | +1.6pp | -2.8% | -0.8% | [-40.83, +42.43] | 1 |
| NHL_F3_allsteam_th18_lead_5-15m | 26 | 0.520 | 0.491 | 0.385 | -13.6pp | -10.6pp | -28.8% | -27.5% | [-70.49, +17.30] | 1 |
| POOLED_F1_allsteam_th12_lead_60-400m | 26 | 0.523 | 0.477 | 0.577 | +5.4pp | +10.0pp | +6.2% | +8.2% | [-34.56, +48.62] | 1 |
| POOLED_F3_allsteam_th18_lead_5-15m | 26 | 0.520 | 0.491 | 0.385 | -13.6pp | -10.6pp | -28.8% | -27.5% | [-70.49, +17.30] | 1 |
| NHL_F3_allsteam_th18_lead_60-400m | 25 | 0.557 | 0.508 | 0.400 | -15.7pp | -10.8pp | -30.7% | -29.5% | [-66.94, +4.25] | 1 |
| POOLED_F3_allsteam_th18_lead_60-400m | 25 | 0.557 | 0.508 | 0.400 | -15.7pp | -10.8pp | -30.7% | -29.5% | [-66.94, +4.25] | 1 |
| NFL_F2_allsteam_th18_lead_5-15m | 24 | 0.512 | 0.490 | 0.417 | -9.5pp | -7.3pp | -21.7% | -20.2% | [-65.90, +29.79] | 1 |
| POOLED_F1_allsteam_th18_lead_5-15m | 23 | 0.483 | 0.484 | 0.174 | -30.9pp | -31.0pp | -65.4% | -64.7% | [-100.00, -34.89] | 1 |
| NBA_F2_allsteam_th18_lead_5-15m | 21 | 0.536 | 0.480 | 0.429 | -10.8pp | -5.1pp | -22.9% | -21.5% | [-57.85, +5.41] | 1 |
| NBA_F1_allsteam_th8_lead_5-15m | 20 | 0.556 | 0.508 | 0.450 | -10.6pp | -5.8pp | -21.8% | -20.5% | [-55.68, +13.15] | 1 |
| NFL_F2_allsteam_th18_lead_60-400m | 20 | 0.512 | 0.467 | 0.700 | +18.8pp | +23.3pp | +31.6% | +34.2% | [-8.57, +67.91] | 1 |
| POOLED_F1_allsteam_th18_lead_60-400m | 20 | 0.515 | 0.475 | 0.650 | +13.5pp | +17.5pp | +21.5% | +23.8% | [-18.25, +60.82] | 1 |
| NBA_F1_allsteam_th12_all | 18 | 0.558 | 0.510 | 0.444 | -11.4pp | -6.5pp | -23.2% | -21.8% | [-61.06, +15.14] | 1 |
| NHL_F1_allsteam_th8_lead_60-400m | 18 | 0.521 | 0.471 | 0.667 | +14.6pp | +19.6pp | +23.2% | +25.6% | [-16.19, +65.32] | 1 |
| NHL_F2_allsteam_th8_lead_60-400m | 17 | 0.460 | 0.453 | 0.353 | -10.7pp | -10.0pp | -26.5% | -24.9% | [-78.02, +27.41] | 1 |
| NHL_F2_allsteam_th12_lead_60-400m | 17 | 0.460 | 0.453 | 0.353 | -10.7pp | -10.0pp | -26.5% | -24.9% | [-78.02, +27.41] | 1 |
| NHL_F2_allsteam_th18_lead_60-400m | 17 | 0.460 | 0.453 | 0.353 | -10.7pp | -10.0pp | -26.5% | -24.9% | [-78.02, +27.41] | 1 |
| NHL_F1_allsteam_th12_lead_60-400m | 16 | 0.510 | 0.467 | 0.750 | +24.0pp | +28.3pp | +41.5% | +44.2% | [-1.23, +73.20] | 1 |
| NBA_F2_allsteam_th8_lead_60-400m | 15 | 0.540 | 0.506 | 0.200 | -34.0pp | -30.6pp | -64.3% | -63.6% | [-100.00, -30.13] | 1 |
| POOLED_F1F2_allsteam_th25_all | 15 | 0.407 | 0.461 | 0.333 | -7.3pp | -12.7pp | -21.9% | -20.0% | [-66.75, +42.91] | 1 |
| NHL_F1_allsteam_th8_lead_5-15m | 14 | 0.460 | 0.475 | 0.214 | -24.6pp | -26.1pp | -55.4% | -54.5% | [-100.00, -14.00] | 1 |
| NHL_F1_allsteam_th12_lead_5-15m | 14 | 0.460 | 0.475 | 0.214 | -24.6pp | -26.1pp | -55.4% | -54.5% | [-100.00, -14.00] | 1 |
| NHL_F1_allsteam_th18_lead_5-15m | 14 | 0.460 | 0.475 | 0.214 | -24.6pp | -26.1pp | -55.4% | -54.5% | [-100.00, -14.00] | 1 |
| NFL_F1_allsteam_th8_all | 14 | 0.522 | 0.500 | 0.286 | -23.6pp | -21.5pp | -47.3% | -46.3% | [-58.57, -27.62] | 1 |
| NBA_F2_allsteam_th12_lead_60-400m | 13 | 0.532 | 0.498 | 0.231 | -30.1pp | -26.7pp | -58.2% | -57.4% | [-86.68, -20.58] | 1 |
| NHL_F1_allsteam_th18_lead_60-400m | 13 | 0.492 | 0.455 | 0.769 | +27.8pp | +31.4pp | +50.4% | +53.4% | [-0.59, +87.57] | 1 |
| NBA_F1_allsteam_th12_lead_5-15m | 12 | 0.543 | 0.511 | 0.333 | -21.0pp | -17.7pp | -40.8% | -39.7% | [-85.83, +11.98] | 1 |
| NBA_F2_allsteam_th18_lead_60-400m | 12 | 0.524 | 0.492 | 0.167 | -35.7pp | -32.5pp | -69.4% | -68.8% | [-100.00, -37.53] | 1 |
| NBA_F1_allsteam_th18_all | 11 | 0.567 | 0.503 | 0.455 | -11.2pp | -4.8pp | -22.6% | -21.2% | [-83.31, +28.35] | 1 |
| NFL_F1_allsteam_th12_all | 11 | 0.522 | 0.502 | 0.273 | -25.0pp | -22.9pp | -49.7% | -48.8% | [-54.29, -47.05] | 1 |
| POOLED_F1F2_allsteam_th8_lead_15-60m | 11 | 0.536 | 0.491 | 0.636 | +10.0pp | +14.5pp | +14.4% | +16.5% | [-28.37, +54.31] | 1 |
| POOLED_F1F2_allsteam_th25_lead_5-15m | 10 | 0.392 | 0.445 | 0.300 | -9.2pp | -14.5pp | -27.2% | -25.4% | [-76.43, +42.70] | 1 |
| POOLED_F2_allsteam_th25_all | 9 | 0.386 | 0.449 | 0.333 | -5.3pp | -11.6pp | -17.9% | -15.8% | [-80.97, +102.60] | 1 |
| NFL_F1_allsteam_th8_lead_5-15m | 8 | 0.522 | 0.507 | 0.375 | -14.7pp | -13.2pp | -30.9% | -29.6% | [-41.24, -24.18] | 1 |
| POOLED_F2_allsteam_th8_lead_15-60m | 8 | 0.525 | 0.488 | 0.625 | +10.0pp | +13.7pp | +14.8% | +16.9% | [-43.96, +61.71] | 1 |
| POOLED_F1F2_allsteam_th12_lead_15-60m | 8 | 0.547 | 0.503 | 0.625 | +7.8pp | +12.2pp | +10.1% | +12.1% | [-45.70, +49.07] | 1 |
| POOLED_F1F2_allsteam_th18_lead_15-60m | 8 | 0.547 | 0.503 | 0.625 | +7.8pp | +12.2pp | +10.1% | +12.1% | [-45.70, +49.07] | 1 |
| NBA_F1_allsteam_th8_lead_60-400m | 7 | 0.558 | 0.504 | 0.429 | -13.0pp | -7.6pp | -25.9% | -24.6% | [-73.52, +32.63] | 1 |
| NFL_F1_allsteam_th18_all | 7 | 0.510 | 0.516 | 0.143 | -36.7pp | -37.3pp | -73.0% | -72.5% | [-100.00, -54.29] | 1 |
| NBA_F1_allsteam_th18_lead_5-15m | 6 | 0.525 | 0.495 | 0.167 | -35.9pp | -32.8pp | -69.4% | -68.9% | [-100.00, +4.22] | 1 |
| NFL_F1_allsteam_th8_lead_60-400m | 6 | 0.522 | 0.492 | 0.167 | -35.5pp | -32.6pp | -69.2% | -68.7% | [-100.00, -5.75] | 1 |
| NFL_F1_allsteam_th12_lead_60-400m | 6 | 0.522 | 0.492 | 0.167 | -35.5pp | -32.6pp | -69.2% | -68.7% | [-100.00, -5.75] | 1 |
| POOLED_F1_allsteam_th25_all | 6 | 0.438 | 0.477 | 0.333 | -10.5pp | -14.4pp | -27.2% | -25.6% | [-100.00, +77.71] | 1 |
| POOLED_F2_allsteam_th12_lead_15-60m | 6 | 0.525 | 0.490 | 0.500 | -2.5pp | +1.0pp | -8.3% | -6.6% | [-100.00, +38.97] | 1 |
| POOLED_F2_allsteam_th18_lead_15-60m | 6 | 0.525 | 0.490 | 0.500 | -2.5pp | +1.0pp | -8.3% | -6.6% | [-100.00, +38.97] | 1 |
| POOLED_F2_allsteam_th25_lead_5-15m | 6 | 0.389 | 0.436 | 0.333 | -5.5pp | -10.2pp | -18.4% | -16.4% | [-100.00, +96.37] | 1 |
| NHL_F1_allsteam_th25_all | 5 | 0.453 | 0.475 | 0.400 | -5.3pp | -7.5pp | -15.4% | -13.6% | [-100.00, +138.10] | 1 |
| NHL_F2_allsteam_th8_lead_15-60m | 5 | 0.478 | 0.454 | 0.600 | +12.2pp | +14.6pp | +20.4% | +22.9% | [-100.00, +96.93] | 1 |
| NFL_F1_allsteam_th12_lead_5-15m | 5 | 0.523 | 0.513 | 0.400 | -12.3pp | -11.3pp | -26.3% | -25.0% | [-100.00, +25.92] | 1 |
| POOLED_F1F2_allsteam_th25_lead_60-400m | 5 | 0.436 | 0.492 | 0.400 | -3.6pp | -9.2pp | -12.3% | -10.3% | [-100.00, +157.97] | 1 |

## 6. Negative control: raw/calibrated model gap >= +15pp WITHOUT sharp steam

| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | ROI taker | ROI maker | date ROI CI | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| POOLED_F1F2_neg_raw>=15pp_nosteam | 2907 | 0.507 | 0.602 | 0.497 | -1.0pp | -10.4pp | -5.7% | -3.9% | [-10.66, -0.89] | 1 |
| POOLED_F1_neg_raw>=15pp_nosteam | 2059 | 0.507 | 0.593 | 0.491 | -1.6pp | -10.2pp | -6.8% | -5.0% | [-11.69, -1.32] | 1 |
| NFL_F1_neg_raw>=15pp_nosteam | 1342 | 0.525 | 0.597 | 0.503 | -2.2pp | -9.4pp | -7.6% | -5.9% | [-15.04, -1.06] | 1 |
| POOLED_F2_neg_raw>=15pp_nosteam | 848 | 0.509 | 0.623 | 0.513 | +0.4pp | -11.0pp | -3.0% | -1.1% | [-14.59, +7.36] | 1 |
| NFL_F2_neg_raw>=15pp_nosteam | 569 | 0.529 | 0.639 | 0.540 | +1.0pp | -10.0pp | -1.8% | +0.0% | [-18.13, +11.88] | 1 |
| NBA_F1_neg_raw>=15pp_nosteam | 491 | 0.462 | 0.593 | 0.458 | -0.4pp | -13.5pp | -5.0% | -3.0% | [-14.49, +4.08] | 1 |
| POOLED_F1F2_neg_model>=15pp_nosteam | 390 | 0.441 | 0.616 | 0.415 | -2.6pp | -20.0pp | -10.0% | -8.0% | [-23.68, +2.89] | 1 |
| NHL_F1_neg_raw>=15pp_nosteam | 226 | 0.499 | 0.567 | 0.491 | -0.8pp | -7.6pp | -5.4% | -3.5% | [-20.70, +9.17] | 1 |
| POOLED_F1_neg_model>=15pp_nosteam | 223 | 0.419 | 0.588 | 0.345 | -7.4pp | -24.3pp | -21.3% | -19.5% | [-37.76, -4.99] | 1 |
| POOLED_F2_neg_model>=15pp_nosteam | 167 | 0.472 | 0.652 | 0.509 | +3.7pp | -14.3pp | +3.5% | +5.7% | [-19.37, +25.20] | 1 |
| NHL_F3_neg_raw>=15pp_nosteam | 163 | 0.477 | 0.594 | 0.374 | -10.3pp | -22.0pp | -24.8% | -23.2% | [-40.60, -2.12] | 1 |
| POOLED_F3_neg_raw>=15pp_nosteam | 163 | 0.477 | 0.594 | 0.374 | -10.3pp | -22.0pp | -24.8% | -23.2% | [-40.60, -2.12] | 1 |
| NBA_F2_neg_raw>=15pp_nosteam | 153 | 0.445 | 0.592 | 0.484 | +3.8pp | -10.9pp | +3.9% | +6.2% | [-13.52, +20.73] | 1 |
| NBA_F1_neg_model>=15pp_nosteam | 140 | 0.422 | 0.594 | 0.386 | -3.6pp | -20.8pp | -12.7% | -10.7% | [-30.50, +5.81] | 1 |
| NHL_F2_neg_raw>=15pp_nosteam | 126 | 0.493 | 0.584 | 0.429 | -6.5pp | -15.5pp | -16.5% | -14.9% | [-32.92, +0.48] | 1 |
| NFL_F2_neg_model>=15pp_nosteam | 80 | 0.530 | 0.725 | 0.600 | +7.0pp | -12.5pp | +9.2% | +11.2% | [-29.74, +47.27] | 1 |
| NBA_F2_neg_model>=15pp_nosteam | 72 | 0.422 | 0.589 | 0.444 | +2.2pp | -14.5pp | +0.6% | +2.9% | [-23.31, +23.87] | 1 |
| NFL_F1_neg_model>=15pp_nosteam | 42 | 0.445 | 0.609 | 0.214 | -23.1pp | -39.4pp | -53.9% | -52.9% | [-84.73, -12.63] | 1 |
| NHL_F1_neg_model>=15pp_nosteam | 41 | 0.383 | 0.548 | 0.341 | -4.1pp | -20.6pp | -15.2% | -13.0% | [-51.15, +24.22] | 1 |
| NHL_F3_neg_model>=15pp_nosteam | 37 | 0.405 | 0.575 | 0.270 | -13.5pp | -30.5pp | -36.5% | -34.9% | [-69.56, +2.33] | 1 |
| POOLED_F3_neg_model>=15pp_nosteam | 37 | 0.405 | 0.575 | 0.270 | -13.5pp | -30.5pp | -36.5% | -34.9% | [-69.56, +2.33] | 1 |
| NHL_F2_neg_model>=15pp_nosteam | 15 | 0.400 | 0.567 | 0.333 | -6.7pp | -23.4pp | -20.7% | -18.7% | [-79.66, +25.24] | 1 |

## 7. Stale-quote half-life (sharp move vs soft-book response)

| Snapshot dt bucket | n | median dt (min) | median response frac | mean response frac | stale share (frac<0.5) | median residual |
|---|---:|---:|---:|---:|---:|---:|
| lead_15-60m | 0 | — | — | — | — | — |
| dt<=5m | 2 | 5.0 | -0.006 | -0.006 | 1.000 | 15.4pp |
| dt_5-15m | 5 | 10.0 | -0.010 | 0.010 | 1.000 | 12.2pp |
| dt_15-60m | 0 | — | — | — | — | — |
| dt_60-400m | 321 | 355.0 | 0.318 | 0.378 | 0.579 | 10.8pp |
| dt>400m | 134 | 1080.0 | 0.090 | 0.385 | 0.552 | 11.8pp |

Exponential half-life fit: `lambda=0.00012/min`, `half_life=5558.6 min` (n=462; log(1-response_frac) OLS; interpret cautiously given 4 snapshot stages).

## 8. Zero-refit Dec 2026 real Kalshi ask forward check

Band rows (spread<=0.05, finite model_p): **4521**. Steam available: **False**.

| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | ROI taker | ROI maker | date ROI CI | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| FWD_NBA_all_band | 235 | 0.601 | 0.619 | 0.643 | +4.2pp | +2.4pp | +3.5% | +5.2% | [-2.94, +12.08] | 0.5155 |
| FWD_NCAAB_all_band | 4257 | 0.542 | 0.620 | 0.540 | -0.2pp | -8.0pp | -3.9% | -2.2% | [-9.62, +0.66] | 0.956 |
| FWD_NCAAB_neg_model>=15pp | 953 | 0.490 | 0.715 | 0.495 | +0.5pp | -22.0pp | -2.9% | -1.0% | [-12.98, +7.44] | 0.956 |
| FWD_NHL_all_band | 29 | 0.580 | 0.564 | 0.655 | +7.6pp | +9.2pp | +9.3% | +11.1% | [-17.61, +31.35] | 0.5155 |
| FWD_POOLED_all_band | 4521 | 0.545 | 0.619 | 0.546 | +0.1pp | -7.3pp | -3.4% | -1.7% | [-8.05, +0.89] | 0.956 |
| FWD_POOLED_neg_model>=15pp | 953 | 0.490 | 0.715 | 0.495 | +0.5pp | -22.0pp | -2.9% | -1.0% | [-12.98, +7.44] | 0.956 |

## 9. Multiplicity and gate

- Family (stale steam + all-steam + negative controls): **306** cells; tested with n>=5: **224**; BH q<=0.05 (ROI): **0**; Holm <=0.05: **0**; min BH q (ROI): 1.0; min BH q (hit-ask): 0.9270729270729271.
- **Gate:** NO EDGE (EDGE=False, DEPLOYABLE_FIX=False).
- EDGE cells (ROI CI>0 both folds, BH q<=0.05, hit>ask both folds): 0. DEPLOYABLE FIX cells: 0.

EDGE set False conservatively because stale-ask steam has no forward Dec 2026 sharp snapshot trigger (odds_hist ends 2026-10-21); DEPLOYABLE FIX reflects replicated F1+F2 post-fee ROI/hit>ask evidence only.

## 10. Artifacts

- `fbq344_hidden_lock_stale_ask_steam.py`, `.json`, `.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Read-only `data/odds_hist.db` via URI `mode=ro`; parquet inputs only; no raw prediction dumps retained; no bets/APIs/secrets/live processes/git push.
