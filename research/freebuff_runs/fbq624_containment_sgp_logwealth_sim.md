# FBQ-624: Containment SGP Portfolio Sizing, 2-Stage Rollovers & Fractional Kelly ($10 -> $1M Sim)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); formal tests=117, BH<=0.05=0, Holm<=0.05=0; F3 ET-date block bootstrap B=5000; F1/F2 B=1000.

## Method
- **Universe**: NBA same-player 2-leg containment SGP `same_pts_tpm_oo` (pts OVER + tpm OVER, same game/player, main lines). p_model = FBQ-587 10k-draw possession-sim residual logistic model trained on prior seasons only (F1 train 2023-24 -> 2024-25; F2 train 2023-24+2024-25 -> 2025-26; F3 train 2023-24..2025-26 -> Dec-2026).
- **Costs**: F1/F2 real-vig `consensus_main` YES asks (fair!=ask audit), F3 real Kalshi main-line YES asks (spread<=0.05, T-60m, ET slate_date, DNP excluded, Nov 28-29 excluded); combo ask = askA*askB*RFQ_CUT; exact per-order ceil taker fee = ceil(0.07*C*P*(1-P)*100)/100; $1.00 minimum all-in ticket; integer contracts.
- **Sizing**: fractional Kelly f=kelly_frac*(p-c_eff)/(1-c_eff), c_eff=P_combo+fee_ceil(P_combo); intra-slate covariance haircut f_i *= 1/sqrt(1+(k-1)*rho_bar); slate/game caps; drawdown throttle; edge-margin floor; tiered ramp.
- **Calibration**: all sizing/selection grid parameters chosen strictly on F1+F2 real-vig pools at the empirical RFQ cut; F3 Dec-2026 evaluated OOS. ET-date block bootstrap resamples whole ET dates (B=5000) for F3 metrics. F1/F2 calibration uses B=2000 path bootstrap. No maker-ROI claim (taker asks only).

## Coverage & guardrails
- Pair panels: {'F1': 4021, 'F2': 3879, 'F3': 938} rows, dates {'F1': 160, 'F2': 159, 'F3': 16}, games {'F1': 434, 'F2': 427, 'F3': 104}, ranges {'F1': ['2024-10-22', '2025-04-13'], 'F2': ['2025-10-21', '2026-04-12'], 'F3': ['2026-12-03', '2026-12-23']}; hit rates {'F1': 0.3462, 'F2': 0.3491, 'F3': 0.274}.
- F3 full coverage gate=True (multi-date quote_time_log + results.jsonl Dec-2026); translated_main_fair rows used=0; consensus_main fair==ask rate=0.000000; F1/F2 ask join coverage=1.0000; hit match=1.0000.
- ET slate dates (America/New_York), Nov 28-29 excluded; F3 B1_market_close unavailable (no real-vig close) -> B1 evaluated on F1/F2 and Kalshi-mid baseline on F3.
- Intra-slate residual covariance (F1/F2): rho_same_game=-0.0162, rho_diff_game=0.0018, rho used (floor 0.05)=0.0500.

## Empirical RFQ cut surface (real_kalshi_combos.jsonl)
- Rows with prod_ask=65, pregame=60, <25x=17, <10x=12, 2-leg pregame=0; containment-specific rows=0.
- **Empirical containment proxy cut = 1.1522** (date-cluster CI [1.002733551641072, 1.2261924945194715]); <10x proxy=1.0991; exact 2-leg pregame proxy=NA (n=0, non-containment); canonical SLQ-028 <25x=1.0854; worst-case=1.1500.
- Note: No 2-leg same-player containment rows exist in real_kalshi_combos.jsonl. Empirical proxy = median cut (combo_price / prod_ask) over pregame <25x-multiple combos; exact 2-leg pregame row(s) reported separately and are non-containment.

## F1/F2 calibration (strictly train-fold selection)
- `pair_sgp2`: n_configs=36, n_valid=36; best=kelly=0.1, max_slate=2, edge_floor=0.0, haircut=False, roll_kelly=0.5, tiered=False.
- `singles`: n_configs=36, n_valid=0; best=kelly=0.1, max_slate=2, edge_floor=0.0, haircut=True, roll_kelly=0.5, tiered=False.
- `sgp4`: n_configs=6, n_valid=0; best=kelly=0.1, max_slate=1, edge_floor=0.0, haircut=True, roll_kelly=0.5, tiered=False.
- `rollover`: n_configs=6, n_valid=4; best=kelly=0.25, max_slate=1, edge_floor=0.0, haircut=True, roll_kelly=0.25, tiered=False.
- `tiered`: n_configs=6, n_valid=6; best=kelly=0.25, max_slate=1, edge_floor=0.0, haircut=True, roll_kelly=0.5, tiered=True.

## F1/F2 OOS portfolio performance (real-vig pools, empirical cut)
| Variant | Fold | median terminal | median logW/slate | P(ruin) | P(10x) | flat ROI |
|---|---|---:|---:|---:|---:|---:|
| A_SINGLES | F1 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.7952 |
| A_SINGLES | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | NA |
| B_SGP2 | F1 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.0610 |
| B_SGP2 | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.0900 |
| E_FKELLY_010 | F1 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.0610 |
| E_FKELLY_010 | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.0900 |
| E_FKELLY_025 | F1 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.0610 |
| E_FKELLY_025 | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.0900 |
| E_FKELLY_050 | F1 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.0610 |
| E_FKELLY_050 | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.0900 |
| C_ROLLOVER2_BEST | F1 | 10.00 | 0.0000 | 0.0000 | 0.0000 | NA |
| C_ROLLOVER2_BEST | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | NA |
| C_ROLLOVER2_ALLIN | F1 | 0.22 | -0.0239 | 0.8860 | 0.1140 | NA |
| C_ROLLOVER2_ALLIN | F2 | 0.20 | -0.0245 | 0.8970 | 0.1030 | NA |
| D_SGP4 | F1 | 10.00 | 0.0000 | 0.0000 | 0.0000 | NA |
| D_SGP4 | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | NA |
| F_TIERED | F1 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.1538 |
| F_TIERED | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.1679 |
| RC_ALL | F1 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.2415 |
| RC_ALL | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.1458 |
| N_NAIVE_KELLY | F1 | 13.57 | 0.0019 | 0.0000 | 0.0070 | 0.0610 |
| N_NAIVE_KELLY | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | 0.0900 |
| BASE_B1 | F1 | 10.00 | 0.0000 | 0.0000 | 0.0000 | NA |
| BASE_B1 | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | NA |

## F3 Dec-2026 OOS performance (primary empirical RFQ cut)
| Variant | median terminal | median logW/slate | point logW | date-CI logW | P(ruin) | P(10x) | P(100x) | P(1000x) | P($1M) | flat ROI | n tickets |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| A_SINGLES | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0708 | 27 |
| B_SGP2 | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | 0.0369 | 43 |
| E_FKELLY_010 | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | 0.0369 | 43 |
| E_FKELLY_025 | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | 0.0369 | 43 |
| E_FKELLY_050 | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | 0.0369 | 43 |
| C_ROLLOVER2_BEST | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | NA | NA |
| C_ROLLOVER2_ALLIN | 0.35 | -0.2096 | -0.2505 | [-1.0064, 0.1789] | 0.9746 | 0.0222 | 0.0000 | 0.0000 | 0.00000 | NA | NA |
| D_SGP4 | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | NA | 0 |
| F_TIERED | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0465 | 16 |
| N_NAIVE_KELLY | 8.91 | -0.0072 | -0.0432 | [-0.1252, 0.0370] | 0.0000 | 0.0012 | 0.0000 | 0.0000 | 0.00000 | 0.0369 | 43 |
| RC1_GAME_CAP | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | 0.0369 | 43 |
| RC2_DD_THROTTLE | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | 0.0369 | 43 |
| RC3_EDGE_FLOOR | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | 0.0369 | 43 |
| RC4_SLATE_CAP | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | 0.0369 | 43 |
| RC_ALL | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | 0.0369 | 43 |
| BASE_B1 | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | NA | 0 |
| BASE_MID | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | NA | 0 |

## F3 RFQ cut sensitivity (median logW/slate; point logW in JSON)
| Variant | empirical=1.1522 | canonical=1.0854 | worst=1.1500 |
|---|---:|---:|---:|
| A_SINGLES | 0.0000 | 0.0000 | 0.0000 |
| B_SGP2 | 0.0000 | 0.0000 | 0.0000 |
| E_FKELLY_025 | 0.0000 | 0.0000 | 0.0000 |
| C_ROLLOVER2_BEST | 0.0000 | 0.0000 | 0.0000 |
| C_ROLLOVER2_ALLIN | -0.2096 | -0.1987 | -0.2138 |
| D_SGP4 | 0.0000 | 0.0000 | 0.0000 |
| F_TIERED | 0.0000 | 0.0000 | 0.0000 |
| RC_ALL | 0.0000 | 0.0000 | 0.0000 |
| N_NAIVE_KELLY | -0.0072 | -0.0375 | -0.0067 |
| BASE_MID | 0.0000 | 0.0000 | 0.0000 |

## Leg-cap sensitivity (E_FKELLY_025 on F3, empirical cut)
- cap=$25/leg: median terminal=10.00, median logW/slate=0.0000, P(ruin)=0.0000, P(10x)=0.0000.
- cap=$100/leg: median terminal=10.00, median logW/slate=0.0000, P(ruin)=0.0000, P(10x)=0.0000.
- cap=$500/leg: median terminal=10.00, median logW/slate=0.0000, P(ruin)=0.0000, P(10x)=0.0000.

## Risk controls vs naive Kelly (full Kelly, no haircut/cap)
| Variant | Fold | logW diff vs naive | logW pass | P(ruin) diff | ruin pass |
|---|---|---:|---|---:|---|
| RC1_GAME_CAP | F1 | -0.4509 | False | 0.0000 | False |
| RC1_GAME_CAP | F2 | 0.0000 | False | 0.0000 | False |
| RC1_GAME_CAP | F3 | -0.0491 | False | 0.0000 | False |
| RC2_DD_THROTTLE | F1 | -0.4509 | False | 0.0000 | False |
| RC2_DD_THROTTLE | F2 | 0.0000 | False | 0.0000 | False |
| RC2_DD_THROTTLE | F3 | -0.0491 | False | 0.0000 | False |
| RC3_EDGE_FLOOR | F1 | -0.4509 | False | 0.0000 | False |
| RC3_EDGE_FLOOR | F2 | 0.0000 | False | 0.0000 | False |
| RC3_EDGE_FLOOR | F3 | -0.0491 | False | 0.0000 | False |
| RC4_SLATE_CAP | F1 | -0.4509 | False | 0.0000 | False |
| RC4_SLATE_CAP | F2 | 0.0000 | False | 0.0000 | False |
| RC4_SLATE_CAP | F3 | -0.0491 | False | 0.0000 | False |
| RC_ALL | F1 | -0.4509 | False | 0.0000 | False |
| RC_ALL | F2 | 0.0000 | False | 0.0000 | False |
| RC_ALL | F3 | -0.0491 | False | 0.0000 | False |
| F_TIERED | F1 | -0.4509 | False | 0.0000 | False |
| F_TIERED | F2 | 0.0000 | False | 0.0000 | False |
| F_TIERED | F3 | -0.0491 | False | 0.0000 | False |

## Formal tests & gates
- n_tests=117, BH<=0.05=0, Holm<=0.05=0.
- F3 growth pass variants: []
- Dominates singles pass: []
- F3 Kalshi-mid baseline pass: [] (prob pass=False); F1/F2 B1 pass: {'B_SGP2': {'F1': False, 'F2': False}, 'E_FKELLY_025': {'F1': False, 'F2': False}, 'RC_ALL': {'F1': False, 'F2': False}} (prob pass=False).
- DEPLOYABLE_FIX: all-3-fold pass=[], any-fold=[].
- BH-passing tests (0): 

## Frozen evaluator + blind recompute (F3 primary panel)
- frozen_evaluator rows=938, metrics={"n": 938, "hit_rate": 0.27398720682302774, "brier": 0.16489820387842974, "log_loss": 0.5093316143578711, "brier_model": 0.16489820387842974, "brier_market": 0.1661704376804084, "brier_skill_vs_market": 0.0076561981766306575, "roi_post_fee": 0.11397816628195037, "p_value_roi_post_fee_le0": 0.022988505747126436, "roi_post_fee_boot95_cluster": [0.0029550685212677303, 0.2187130154290069], "p_value_roi_post_fee_le0_row": 0.01649175412293853}
- blind_recompute result=PROMOTE_OK, n_recomputed=938, split_checked=None.

## Guardrails & artifacts
- Read-only sources (parquet/jsonl only; no SQLite opened); no live wiring/API/bets/secrets; no git push. translated_main_fair rows used=0; real-vig consensus_main / real Kalshi asks only; ET slate dates; Nov 28-29 excluded; exact ceil taker fees; $1 min ticket; maker claim=False.
- Script `fbq624_containment_sgp_logwealth_sim.py`, JSON `fbq624_containment_sgp_logwealth_sim.json`, MD `fbq624_containment_sgp_logwealth_sim.md`, preds parquet `fbq624_containment_sgp_logwealth_sim_preds.parquet`; temp frozen/blind files deleted; no variant prediction dumps kept.
