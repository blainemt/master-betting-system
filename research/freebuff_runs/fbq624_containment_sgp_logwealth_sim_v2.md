# FBQ-624: Containment SGP Portfolio Sizing, 2-Stage Rollovers & Fractional Kelly ($10 -> $1M Sim)

**Verdict: DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True); formal tests=93, BH<=0.05=28, Holm<=0.05=22; F3 ET-date block bootstrap B=5000; F1/F2 B=3000.

## Method
- **Universe**: NBA same-player 2-leg containment SGP `same_pts_tpm_oo` (pts OVER + tpm OVER, same game/player, main lines). p_model = FBQ-587 10k-draw possession-sim residual logistic model trained on prior seasons only (F1 train 2023-24 -> 2024-25; F2 train 2023-24+2024-25 -> 2025-26; F3 train 2023-24..2025-26 -> Dec-2026).
- **Costs**: F1/F2 real-vig `consensus_main` YES asks (fair!=ask audit), F3 real Kalshi main-line YES asks (spread<=0.05, T-60m, ET slate_date, DNP excluded, Nov 28-29 excluded); combo ask = askA*askB*RFQ_CUT; exact per-order ceil taker fee = ceil(0.07*C*P*(1-P)*100)/100; $1.00 minimum all-in ticket; integer contracts.
- **Sizing**: fractional Kelly f=kelly_frac*(p-c_eff)/(1-c_eff), c_eff=P_combo+fee_ceil(P_combo); intra-slate covariance haircut f_i *= 1/sqrt(1+(k-1)*rho_bar); slate/game caps; drawdown throttle; edge-margin floor; tiered ramp.
- **Calibration**: all sizing/selection grid parameters chosen strictly on F1+F2 real-vig pools at the empirical RFQ cut; F3 Dec-2026 evaluated OOS. ET-date block bootstrap resamples whole ET dates (B=5000) for F3 metrics. F1/F2 evaluation uses B=3000 path bootstrap. Calibration enforces P(ruin)<=5%: valid candidates require a positive slate_cap<=0.50, which bounds each slate's loss by cap*bank; with the $1 min ticket the bankroll cannot fall below $1 (ruin=0 by construction; verified in F1/F2/F3 bootstrap). No maker-ROI claim (taker asks only).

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
- `pair_sgp2`: n_configs=216, n_valid=216; best=kelly=0.5, max_slate=2, edge_floor=0.0, haircut=True, slate_cap=0.25, roll_kelly=0.5, tiered=False.
- `singles`: n_configs=108, n_valid=108; best=kelly=0.1, max_slate=2, edge_floor=0.0, haircut=True, slate_cap=0.25, roll_kelly=0.5, tiered=False.
- `sgp4`: n_configs=36, n_valid=36; best=kelly=0.1, max_slate=2, edge_floor=0.0, haircut=True, slate_cap=0.35, roll_kelly=0.5, tiered=False.
- `rollover`: n_configs=24, n_valid=18; best=kelly=0.25, max_slate=1, edge_floor=0.0, haircut=True, slate_cap=0.5, roll_kelly=0.5, tiered=False.
- `tiered`: n_configs=18, n_valid=18; best=kelly=0.25, max_slate=1, edge_floor=0.0, haircut=True, slate_cap=0.5, roll_kelly=0.5, tiered=True.

## F1/F2 OOS portfolio performance (real-vig pools, empirical cut)
| Variant | Fold | median terminal | median logW/slate | P(ruin) | P(10x) | cand flat ROI | placed ROI | placed n |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A_SINGLES | F1 | 10.89 | 0.0005 | 0.0000 | 0.0000 | 0.7952 | 0.7952 | 1 |
| A_SINGLES | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | NA | NA | NA |
| B_SGP2 | F1 | 13.28 | 0.0018 | 0.0000 | 0.0187 | 0.0610 | 0.0507 | 360 |
| B_SGP2 | F2 | 31.14 | 0.0071 | 0.0000 | 0.0963 | 0.0900 | -0.0580 | 93 |
| E_FKELLY_010 | F1 | 40.80 | 0.0088 | 0.0000 | 0.0357 | 0.1272 | 0.1284 | 293 |
| E_FKELLY_010 | F2 | 35.73 | 0.0080 | 0.0000 | 0.0567 | 0.1156 | 0.1260 | 280 |
| E_FKELLY_025 | F1 | 40.80 | 0.0088 | 0.0000 | 0.0447 | 0.1272 | 0.1304 | 293 |
| E_FKELLY_025 | F2 | 35.73 | 0.0080 | 0.0000 | 0.0580 | 0.1156 | 0.1260 | 280 |
| E_FKELLY_050 | F1 | 43.59 | 0.0092 | 0.0000 | 0.1250 | 0.1272 | 0.1452 | 293 |
| E_FKELLY_050 | F2 | 35.80 | 0.0080 | 0.0000 | 0.0677 | 0.1156 | 0.1234 | 280 |
| C_ROLLOVER2_BEST | F1 | 35.58 | 0.0079 | 0.0000 | 0.0190 | NA | 0.1573 | 159 |
| C_ROLLOVER2_BEST | F2 | 39.43 | 0.0086 | 0.0000 | 0.0060 | NA | 0.1647 | 159 |
| C_ROLLOVER2_ALLIN | F1 | 0.21 | -0.0240 | 0.9010 | 0.0990 | NA | -0.1015 | 3 |
| C_ROLLOVER2_ALLIN | F2 | 0.21 | -0.0243 | 0.9010 | 0.0987 | NA | -1.0000 | 1 |
| D_SGP4 | F1 | 2.65 | -0.0083 | 0.0000 | 0.1817 | 0.2935 | 0.2746 | 219 |
| D_SGP4 | F2 | 81.73 | 0.0132 | 0.0000 | 0.4677 | 0.5132 | 0.5755 | 225 |
| F_TIERED | F1 | 34.54 | 0.0077 | 0.0000 | 0.0010 | 0.1538 | 0.1459 | 159 |
| F_TIERED | F2 | 39.65 | 0.0087 | 0.0000 | 0.0027 | 0.1679 | 0.1693 | 159 |
| RC_ALL | F1 | 48.27 | 0.0098 | 0.0000 | 0.0097 | 0.3083 | 0.3067 | 128 |
| RC_ALL | F2 | 6.68 | -0.0025 | 0.0000 | 0.0000 | 0.1275 | -0.5456 | 6 |
| N_NAIVE_KELLY | F1 | 29.37 | 0.0067 | 0.4523 | 0.2660 | 0.0610 | 0.1046 | 378 |
| N_NAIVE_KELLY | F2 | 41.89 | 0.0090 | 0.3793 | 0.1983 | 0.0900 | 0.0958 | 385 |
| BASE_B1 | F1 | 10.00 | 0.0000 | 0.0000 | 0.0000 | NA | NA | NA |
| BASE_B1 | F2 | 10.00 | 0.0000 | 0.0000 | 0.0000 | NA | NA | NA |

## F3 Dec-2026 OOS performance (primary empirical RFQ cut)
| Variant | median terminal | median logW/slate | point logW | date-CI logW | P(ruin) | P(10x) | P(100x) | P(1000x) | P($1M) | placed ROI | placed n |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| A_SINGLES | 10.57 | 0.0035 | -0.0069 | [-0.0430, 0.0242] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0385 | 16 |
| B_SGP2 | 8.24 | -0.0121 | -0.0164 | [-0.0719, 0.0394] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0948 | 19 |
| E_FKELLY_010 | 8.77 | -0.0082 | -0.0112 | [-0.0677, 0.0445] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0555 | 23 |
| E_FKELLY_025 | 8.77 | -0.0082 | -0.0112 | [-0.0694, 0.0443] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0555 | 23 |
| E_FKELLY_050 | 8.76 | -0.0082 | -0.0112 | [-0.0708, 0.0436] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0555 | 23 |
| C_ROLLOVER2_BEST | 9.12 | -0.0057 | -0.0063 | [-0.0545, 0.0405] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0456 | 16 |
| C_ROLLOVER2_ALLIN | 0.35 | -0.2096 | -0.2505 | [-1.0064, 0.1789] | 0.9746 | 0.0222 | 0.0000 | 0.0000 | 0.00000 | -0.0712 | 5 |
| D_SGP4 | 27.26 | 0.0627 | 0.0636 | [-0.0166, 0.1546] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | 0.5636 | 27 |
| F_TIERED | 9.12 | -0.0057 | -0.0063 | [-0.0553, 0.0386] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0456 | 16 |
| N_NAIVE_KELLY | 10.79 | 0.0048 | 0.0095 | [-0.0941, 0.1052] | 0.1592 | 0.0014 | 0.0000 | 0.0000 | 0.00000 | 0.0264 | 43 |
| RC1_GAME_CAP | 8.77 | -0.0082 | -0.0112 | [-0.0681, 0.0441] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0555 | 23 |
| RC2_DD_THROTTLE | 8.77 | -0.0082 | -0.0112 | [-0.0688, 0.0443] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0555 | 23 |
| RC3_EDGE_FLOOR | 8.77 | -0.0082 | -0.0112 | [-0.0686, 0.0447] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.0555 | 23 |
| RC4_SLATE_CAP | 8.08 | -0.0133 | -0.0219 | [-0.0647, 0.0186] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.1746 | 13 |
| RC_ALL | 8.08 | -0.0133 | -0.0219 | [-0.0652, 0.0204] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | -0.1746 | 13 |
| BASE_B1 | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | NA | NA |
| BASE_MID | 10.00 | 0.0000 | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.00000 | NA | NA |

## F3 RFQ cut sensitivity (median logW/slate; point logW in JSON)
| Variant | empirical=1.1522 | canonical=1.0854 | worst=1.1500 |
|---|---:|---:|---:|
| A_SINGLES | 0.0035 | 0.0035 | 0.0035 |
| B_SGP2 | -0.0121 | -0.0034 | -0.0100 |
| E_FKELLY_025 | -0.0082 | -0.0014 | -0.0071 |
| C_ROLLOVER2_BEST | -0.0057 | 0.0056 | -0.0055 |
| C_ROLLOVER2_ALLIN | -0.2096 | -0.1987 | -0.2138 |
| D_SGP4 | 0.0627 | 0.0482 | 0.0628 |
| F_TIERED | -0.0057 | 0.0057 | -0.0055 |
| RC_ALL | -0.0133 | 0.0065 | -0.0123 |
| N_NAIVE_KELLY | 0.0048 | -0.0157 | 0.0050 |
| BASE_MID | 0.0000 | 0.0000 | 0.0000 |

## Leg-cap sensitivity (E_FKELLY_025 on F3, empirical cut)
- cap=$25/leg: median terminal=8.77, median logW/slate=-0.0082, P(ruin)=0.0000, P(10x)=0.0000.
- cap=$100/leg: median terminal=8.77, median logW/slate=-0.0082, P(ruin)=0.0000, P(10x)=0.0000.
- cap=$500/leg: median terminal=8.77, median logW/slate=-0.0082, P(ruin)=0.0000, P(10x)=0.0000.

## Slate-cap sensitivity (E_FKELLY_025 config, $10 bankroll; ruin-constraint tradeoff)
| slate_cap | F1 point logW | F2 point logW | F3 median terminal | F3 point logW | F3 P(ruin) | F3 placed ROI | F3 placed n |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.15 | 0.0096 | -0.0025 | 8.08 | -0.0219 | 0.0000 | -0.1746 | 13 |
| 0.25 | 0.0107 | 0.0103 | 8.77 | -0.0112 | 0.0000 | -0.0555 | 23 |
| 0.35 | 0.0107 | -0.0080 | 10.64 | 0.0103 | 0.0000 | 0.0448 | 31 |
| 0.5 | 0.0107 | -0.0111 | 11.60 | 0.0103 | 0.0000 | 0.0448 | 31 |
| None | 0.0107 | 0.0107 | 11.91 | 0.0103 | 0.1120 | 0.0448 | 31 |

## Risk controls vs naive Kelly (full Kelly, no haircut/cap)
| Variant | Fold | logW diff vs naive | logW pass | P(ruin) diff | ruin pass |
|---|---|---:|---|---:|---|
| RC1_GAME_CAP | F1 | -0.0009 | False | -0.4523 | True |
| RC1_GAME_CAP | F2 | -0.0010 | False | -0.3793 | True |
| RC1_GAME_CAP | F3 | -0.0208 | False | -0.1592 | True |
| RC2_DD_THROTTLE | F1 | -0.0009 | False | -0.4523 | True |
| RC2_DD_THROTTLE | F2 | -0.0010 | False | -0.3793 | True |
| RC2_DD_THROTTLE | F3 | -0.0208 | False | -0.1592 | True |
| RC3_EDGE_FLOOR | F1 | -0.0040 | False | -0.4523 | True |
| RC3_EDGE_FLOOR | F2 | -0.0104 | False | -0.3793 | True |
| RC3_EDGE_FLOOR | F3 | -0.0208 | False | -0.1592 | True |
| RC4_SLATE_CAP | F1 | -0.0020 | False | -0.4523 | True |
| RC4_SLATE_CAP | F2 | -0.0139 | False | -0.3793 | True |
| RC4_SLATE_CAP | F3 | -0.0315 | False | -0.1592 | True |
| RC_ALL | F1 | -0.0008 | False | -0.4523 | True |
| RC_ALL | F2 | -0.0141 | False | -0.3793 | True |
| RC_ALL | F3 | -0.0315 | False | -0.1592 | True |
| F_TIERED | F1 | -0.0034 | False | -0.4523 | True |
| F_TIERED | F2 | -0.0022 | False | -0.3793 | True |
| F_TIERED | F3 | -0.0158 | False | -0.1592 | True |

## Formal tests & gates
- n_tests=93, BH<=0.05=28, Holm<=0.05=22.
- F3 growth pass variants: []
- Dominates singles pass: []
- F3 Kalshi-mid baseline pass: [] (prob pass=True); F1/F2 B1 pass: {'B_SGP2': {'F1': False, 'F2': False}, 'E_FKELLY_025': {'F1': False, 'F2': False}, 'RC_ALL': {'F1': True, 'F2': False}} (prob pass=True).
- DEPLOYABLE_FIX: all-3-fold pass=['RC1_GAME_CAP', 'RC2_DD_THROTTLE', 'RC3_EDGE_FLOOR', 'RC4_SLATE_CAP', 'RC_ALL', 'F_TIERED'], any-fold=['RC1_GAME_CAP', 'RC2_DD_THROTTLE', 'RC3_EDGE_FLOOR', 'RC4_SLATE_CAP', 'RC_ALL', 'F_TIERED'].
- BH-passing tests (28): F1|PROB|brier|vs_p_b1|date, F1|PROB|logloss|vs_p_b1|date, F2|PROB|brier|vs_p_b1|date, F2|PROB|logloss|vs_p_b1|date, F3|PROB|brier|vs_p_mid|date, F3|PROB|logloss|vs_p_mid|date, F3|PROB|brier|vs_p_mid|gid, F3|PROB|logloss|vs_p_mid|gid, F1|RC_ALL|logw_gt0, F1|RC_ALL|vs_BASE_B1|logw, F1|RC1_GAME_CAP|vs_NAIVE|ruin, F1|RC2_DD_THROTTLE|vs_NAIVE|ruin, F1|RC3_EDGE_FLOOR|vs_NAIVE|ruin, F1|RC4_SLATE_CAP|vs_NAIVE|ruin, F1|RC_ALL|vs_NAIVE|ruin, F1|F_TIERED|vs_NAIVE|ruin, F2|RC1_GAME_CAP|vs_NAIVE|ruin, F2|RC2_DD_THROTTLE|vs_NAIVE|ruin, F2|RC3_EDGE_FLOOR|vs_NAIVE|ruin, F2|RC4_SLATE_CAP|vs_NAIVE|ruin, F2|RC_ALL|vs_NAIVE|ruin, F2|F_TIERED|vs_NAIVE|ruin, F3|RC1_GAME_CAP|vs_NAIVE|ruin, F3|RC2_DD_THROTTLE|vs_NAIVE|ruin, F3|RC3_EDGE_FLOOR|vs_NAIVE|ruin, F3|RC4_SLATE_CAP|vs_NAIVE|ruin, F3|RC_ALL|vs_NAIVE|ruin, F3|F_TIERED|vs_NAIVE|ruin

## Frozen evaluator + blind recompute (F3 primary panel)
- frozen_evaluator rows=938, metrics={"n": 938, "hit_rate": 0.27398720682302774, "brier": 0.16489820387842974, "log_loss": 0.5093316143578711, "brier_model": 0.16489820387842974, "brier_market": 0.1661704376804084, "brier_skill_vs_market": 0.0076561981766306575, "roi_post_fee": 0.11397816628195037, "p_value_roi_post_fee_le0": 0.022988505747126436, "roi_post_fee_boot95_cluster": [0.0029550685212677303, 0.2187130154290069], "p_value_roi_post_fee_le0_row": 0.01649175412293853}
- blind_recompute result=PROMOTE_OK, n_recomputed=938, split_checked=None.

## Guardrails & artifacts
- Read-only sources (parquet/jsonl only; no SQLite opened); no live wiring/API/bets/secrets; no git push. translated_main_fair rows used=0; real-vig consensus_main / real Kalshi asks only; ET slate dates; Nov 28-29 excluded; exact ceil taker fees; $1 min ticket; maker claim=False.
- Script `fbq624_containment_sgp_logwealth_sim_v2.py`, JSON `fbq624_containment_sgp_logwealth_sim_v2.json`, MD `fbq624_containment_sgp_logwealth_sim_v2.md`, preds parquet `fbq624_containment_sgp_logwealth_sim_v2_preds.parquet`; temp frozen/blind files deleted; no variant prediction dumps kept.
