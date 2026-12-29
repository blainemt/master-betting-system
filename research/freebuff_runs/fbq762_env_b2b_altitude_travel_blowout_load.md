# FBQ-762 — Compounded Travel, Altitude, and Blowout Workload

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Research only; taker-only, no maker claim, no bets/orders/APIs/secrets; read-only SQLite `data/odds_hist.db?mode=ro` (sqlite_ok=True); B=1000 clustered bootstrap by gid and ET date.

## Hypotheses
- H1: altitude visitors after OT / unusually long starter minutes (compound load) predict unders better than altitude alone.
- H2: eastward time-zone shift before an early tip reduces Q1 scoring more than full-game scoring.
- H3: returning players on the 2nd night of a B2B are pulled earlier in blowouts than healthy starters.
- H4: coaches who historically shorten rotations after rest restore returning players faster on home games after 2+ rest days.

## Data, joins, and guardrails
- Historical prop panel: fs_nba_base rows after filters/box join=73,708 over {'2023-24': 25149, '2024-25': 25011, '2025-26': 23548}; real-vig consensus main share=1.0000; YES spread<=0.05 share=0.9973, NO spread<=0.05 share=0.9934; mkt feature coverage=1.0000; altitude rows=533.
- Feature join: prev_ot coverage=0.9862, gsr coverage=1.0000, pf_prev_ot agreement=0.9862, first_back vs gsr1 agreement=0.9532.
- F3 quote/results: raw joined rows=28,502 over 17 ET dates; main-line rows=10,478 over 17 dates; box-matched rows=9,956 over 16 dates; feature rows=9,956 over 16 dates; pid match=0.9983; home cov=0.8317; early_tip cov=1.0000; PBP prev_q1 cov=0.9630.
- F3 full coverage gate (15+ ET dates, 23k+ legs): True (global Dec-2026 settled rows=31540, settled dates=24, ticker map=31153); F3 is secondary.
- Guardrails: `translated_main_fair` zero-vig rows never used; real-vig consensus main only; exact ceil fee; spread proxy <=0.05; DNP excluded; Nov 28-29 excluded; ET slate dates converted with America/New_York; no maker-ROI claim (shadow_quotes.db unavailable/empty); no synthetic combo pricing.

## Walk-forward OOS prediction metrics (YES/over rows; market = real-vig fair F1/F2, Kalshi mid F3)
| Fold | Scope | Variant | n | dates | Brier model | Brier market | dBrier | CI gid lo | CI gid hi | CI date lo | CI date hi | dBrier vs parent | dLL | dLL vs parent | q BH gid | q Holm gid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | ALL | H1_ALT_LOAD | 24974 | 161 | 0.2451 | 0.2448 | 0.0003 | 0.0001 | 0.0005 | 0.0000 | 0.0005 | 0.0001 | 0.0006 | 0.0003 | 1.0000 | 1.0000 |
| F1 | ALL | H1_OT | 24974 | 161 | 0.2450 | 0.2448 | 0.0002 | -0.0001 | 0.0004 | -0.0001 | 0.0004 | -0.0000 | 0.0003 | -0.0000 | 1.0000 | 1.0000 |
| F1 | ALL | H1_STARTER | 24974 | 161 | 0.2450 | 0.2448 | 0.0002 | -0.0000 | 0.0004 | -0.0001 | 0.0004 | 0.0000 | 0.0004 | 0.0000 | 1.0000 | 1.0000 |
| F1 | ALL | H2_TZ_EARLY | 24974 | 161 | 0.2450 | 0.2448 | 0.0002 | -0.0000 | 0.0004 | -0.0001 | 0.0005 | 0.0000 | 0.0004 | 0.0001 | 1.0000 | 1.0000 |
| F1 | ALL | H3_RET_B2B_BLOW | 24974 | 161 | 0.2450 | 0.2448 | 0.0002 | -0.0001 | 0.0005 | -0.0001 | 0.0005 | 0.0001 | 0.0005 | 0.0001 | 1.0000 | 1.0000 |
| F1 | ALL | H4_COACH_REST | 24974 | 161 | 0.2451 | 0.2448 | 0.0003 | 0.0001 | 0.0006 | 0.0000 | 0.0006 | 0.0002 | 0.0007 | 0.0003 | 1.0000 | 1.0000 |
| F1 | ALL | PARENT | 24974 | 161 | 0.2450 | 0.2448 | 0.0002 | -0.0001 | 0.0004 | -0.0001 | 0.0004 | 0.0000 | 0.0003 | 0.0000 | 1.0000 | 1.0000 |
| F1 | ALL | V_ALL | 24974 | 161 | 0.2454 | 0.2448 | 0.0006 | 0.0003 | 0.0010 | 0.0003 | 0.0010 | 0.0005 | 0.0013 | 0.0010 | 1.0000 | 1.0000 |
| F2 | ALL | H1_ALT_LOAD | 23446 | 159 | 0.2456 | 0.2454 | 0.0002 | -0.0000 | 0.0004 | 0.0000 | 0.0004 | 0.0000 | 0.0004 | 0.0000 | 1.0000 | 1.0000 |
| F2 | ALL | H1_OT | 23446 | 159 | 0.2456 | 0.2454 | 0.0002 | -0.0000 | 0.0004 | -0.0000 | 0.0004 | -0.0000 | 0.0003 | -0.0000 | 1.0000 | 1.0000 |
| F2 | ALL | H1_STARTER | 23446 | 159 | 0.2456 | 0.2454 | 0.0002 | -0.0000 | 0.0003 | -0.0000 | 0.0003 | -0.0000 | 0.0003 | -0.0000 | 1.0000 | 1.0000 |
| F2 | ALL | H2_TZ_EARLY | 23446 | 159 | 0.2457 | 0.2454 | 0.0002 | 0.0000 | 0.0004 | 0.0000 | 0.0004 | 0.0000 | 0.0004 | 0.0001 | 1.0000 | 1.0000 |
| F2 | ALL | H3_RET_B2B_BLOW | 23446 | 159 | 0.2456 | 0.2454 | 0.0002 | -0.0001 | 0.0004 | -0.0001 | 0.0004 | -0.0000 | 0.0003 | -0.0000 | 1.0000 | 1.0000 |
| F2 | ALL | H4_COACH_REST | 23446 | 159 | 0.2456 | 0.2454 | 0.0002 | 0.0000 | 0.0004 | 0.0000 | 0.0004 | 0.0000 | 0.0004 | 0.0000 | 1.0000 | 1.0000 |
| F2 | ALL | PARENT | 23446 | 159 | 0.2456 | 0.2454 | 0.0002 | -0.0000 | 0.0004 | 0.0000 | 0.0004 | 0.0000 | 0.0004 | 0.0000 | 1.0000 | 1.0000 |
| F2 | ALL | V_ALL | 23446 | 159 | 0.2457 | 0.2454 | 0.0002 | -0.0000 | 0.0005 | 0.0000 | 0.0005 | 0.0001 | 0.0005 | 0.0001 | 1.0000 | 1.0000 |
| F2_PBP_SUPP_2526 | PBP_SUPP | PARENT | 8798 | 64 | 0.2457 | 0.2455 | 0.0002 | -0.0003 | 0.0008 | -0.0004 | 0.0008 | 0.0000 | 0.0004 | 0.0000 | 1.0000 | 1.0000 |
| F2_PBP_SUPP_2526 | PBP_SUPP | PARENT_PBP_C7 | 8798 | 64 | 0.2457 | 0.2455 | 0.0002 | -0.0003 | 0.0008 | -0.0004 | 0.0008 | 0.0000 | 0.0004 | 0.0000 | 1.0000 | 1.0000 |
| F2_PBP_SUPP_2526 | PBP_SUPP | PARENT_PBP_C7C9 | 8798 | 64 | 0.2457 | 0.2455 | 0.0002 | -0.0003 | 0.0008 | -0.0004 | 0.0008 | 0.0000 | 0.0004 | 0.0000 | 1.0000 | 1.0000 |
| F2_PBP_SUPP_2526 | PBP_SUPP | PARENT_PBP_C9 | 8798 | 64 | 0.2457 | 0.2455 | 0.0002 | -0.0003 | 0.0008 | -0.0004 | 0.0008 | 0.0000 | 0.0004 | 0.0000 | 1.0000 | 1.0000 |
| F3 | ALL | H1_ALT_LOAD | 4978 | 16 | 0.1776 | 0.1774 | 0.0001 | -0.0001 | 0.0004 | -0.0000 | 0.0004 | 0.0000 | 0.0004 | 0.0000 | 1.0000 | 1.0000 |
| F3 | ALL | H1_OT | 4978 | 16 | 0.1776 | 0.1774 | 0.0002 | -0.0001 | 0.0004 | -0.0000 | 0.0004 | 0.0000 | 0.0005 | 0.0001 | 1.0000 | 1.0000 |
| F3 | ALL | H1_STARTER | 4978 | 16 | 0.1775 | 0.1774 | 0.0001 | -0.0001 | 0.0004 | -0.0000 | 0.0003 | -0.0000 | 0.0004 | -0.0000 | 1.0000 | 1.0000 |
| F3 | ALL | H2_TZ_EARLY | 4978 | 16 | 0.1775 | 0.1774 | 0.0001 | -0.0001 | 0.0004 | -0.0000 | 0.0003 | -0.0000 | 0.0004 | -0.0000 | 1.0000 | 1.0000 |
| F3 | ALL | H3_RET_B2B_BLOW | 4978 | 16 | 0.1775 | 0.1774 | 0.0001 | -0.0002 | 0.0003 | -0.0001 | 0.0003 | -0.0001 | 0.0003 | -0.0001 | 1.0000 | 1.0000 |
| F3 | ALL | H4_COACH_REST | 4978 | 16 | 0.1775 | 0.1774 | 0.0001 | -0.0001 | 0.0003 | -0.0000 | 0.0003 | -0.0000 | 0.0003 | -0.0000 | 1.0000 | 1.0000 |
| F3 | ALL | PARENT | 4978 | 16 | 0.1775 | 0.1774 | 0.0001 | -0.0001 | 0.0004 | -0.0000 | 0.0003 | 0.0000 | 0.0004 | 0.0000 | 1.0000 | 1.0000 |
| F3 | ALL | V_ALL | 4978 | 16 | 0.1775 | 0.1774 | 0.0001 | -0.0002 | 0.0004 | -0.0001 | 0.0003 | -0.0001 | 0.0002 | -0.0002 | 1.0000 | 1.0000 |

### F3 secondary metrics vs Kalshi mid and ask
| Variant | n | dates | Brier model | Brier mid | Brier ask | dBrier vs mid | dBrier vs ask | dLL vs mid | q BH gid |
|---|---|---|---|---|---|---|---|---|---|
| PARENT | 4978 | 16 | 0.1775 | 0.1774 | 0.1776 | 0.0001 | -0.0000 | 0.0004 | 1.0000 |
| H1_ALT_LOAD | 4978 | 16 | 0.1776 | 0.1774 | 0.1776 | 0.0001 | -0.0000 | 0.0004 | 1.0000 |
| H1_OT | 4978 | 16 | 0.1776 | 0.1774 | 0.1776 | 0.0002 | -0.0000 | 0.0005 | 1.0000 |
| H1_STARTER | 4978 | 16 | 0.1775 | 0.1774 | 0.1776 | 0.0001 | -0.0000 | 0.0004 | 1.0000 |
| H2_TZ_EARLY | 4978 | 16 | 0.1775 | 0.1774 | 0.1776 | 0.0001 | -0.0000 | 0.0004 | 1.0000 |
| H3_RET_B2B_BLOW | 4978 | 16 | 0.1775 | 0.1774 | 0.1776 | 0.0001 | -0.0001 | 0.0003 | 1.0000 |
| H4_COACH_REST | 4978 | 16 | 0.1775 | 0.1774 | 0.1776 | 0.0001 | -0.0001 | 0.0003 | 1.0000 |
| V_ALL | 4978 | 16 | 0.1775 | 0.1774 | 0.1776 | 0.0001 | -0.0001 | 0.0002 | 1.0000 |

## Fee-adjusted taker ROI (flat $10/contract at real ask, ask 0.20-0.85, exact ceil fee)
| Fold | Variant | threshold | thr | n | dates | ROI | profit $ | staked $ | CI date lo | CI date hi | CI gid lo | CI gid hi | q BH date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | PARENT | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | H1_ALT_LOAD | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | H1_OT | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | H1_STARTER | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | H2_TZ_EARLY | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | H3_RET_B2B_BLOW | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | H4_COACH_REST | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | V_ALL | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | U_C1_PREV_OT | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | U_C2_STARTER_LOAD | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | U_C3_ROT10 | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | U_C4_BENCH_SHARE | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | U_C5_TS_RESID | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | U_C6_RIM_RATE | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F1 | U_C8_MKT_DISP | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | PARENT | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | H1_ALT_LOAD | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | H1_OT | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | H1_STARTER | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | H2_TZ_EARLY | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | H3_RET_B2B_BLOW | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | H4_COACH_REST | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | V_ALL | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | U_C1_PREV_OT | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | U_C2_STARTER_LOAD | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | U_C3_ROT10 | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | U_C4_BENCH_SHARE | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | U_C5_TS_RESID | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | U_C6_RIM_RATE | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F2 | U_C8_MKT_DISP | train_selected | 0.03 | 0 | 0 | NA | 0.00 | 0.00 | NA | NA | NA | NA | 1.0000 |
| F3 | PARENT | fixed03 | 0.03 | 14 | 2 | -0.0588 | -8.23 | 140.00 | -0.3989 | 0.1302 | -0.3989 | 0.1302 | 1.0000 |
| F3 | H1_ALT_LOAD | fixed03 | 0.03 | 41 | 3 | 0.0078 | 3.21 | 410.00 | -0.1146 | 0.0882 | -0.1410 | 0.1496 | 1.0000 |
| F3 | H1_OT | fixed03 | 0.03 | 57 | 3 | 0.0063 | 3.61 | 570.00 | -0.2106 | 0.1879 | -0.2496 | 0.2964 | 1.0000 |
| F3 | H1_STARTER | fixed03 | 0.03 | 11 | 2 | -0.0820 | -9.02 | 110.00 | -1.0368 | 0.1302 | -1.0368 | 0.1302 | 1.0000 |
| F3 | H2_TZ_EARLY | fixed03 | 0.03 | 15 | 2 | -0.0226 | -3.38 | 150.00 | -0.2516 | 0.1302 | -0.2516 | 0.1302 | 1.0000 |
| F3 | H3_RET_B2B_BLOW | fixed03 | 0.03 | 6 | 2 | 0.2242 | 13.45 | 60.00 | -1.0385 | 0.4768 | -1.0385 | 0.4768 | 1.0000 |
| F3 | H4_COACH_REST | fixed03 | 0.03 | 14 | 2 | -0.0588 | -8.23 | 140.00 | -0.3989 | 0.1302 | -0.3989 | 0.1302 | 1.0000 |
| F3 | V_ALL | fixed03 | 0.03 | 39 | 3 | 0.0307 | 11.97 | 390.00 | -0.0245 | 0.1013 | -0.0399 | 0.1358 | 1.0000 |
| F3 | U_C1_PREV_OT | fixed03 | 0.03 | 8 | 2 | -0.0898 | -7.18 | 80.00 | -1.0368 | 0.2259 | -1.0368 | 0.2259 | 1.0000 |
| F3 | U_C2_STARTER_LOAD | fixed03 | 0.03 | 12 | 2 | -0.0289 | -3.47 | 120.00 | -0.5060 | 0.1302 | -0.5060 | 0.1302 | 1.0000 |
| F3 | U_C3_ROT10 | fixed03 | 0.03 | 14 | 2 | -0.0588 | -8.23 | 140.00 | -0.3989 | 0.1302 | -0.3989 | 0.1302 | 1.0000 |
| F3 | U_C4_BENCH_SHARE | fixed03 | 0.03 | 14 | 2 | -0.0588 | -8.23 | 140.00 | -0.3989 | 0.1302 | -0.3989 | 0.1302 | 1.0000 |
| F3 | U_C5_TS_RESID | fixed03 | 0.03 | 11 | 2 | -0.0697 | -7.67 | 110.00 | -0.5060 | 0.0939 | -0.5060 | 0.0939 | 1.0000 |
| F3 | U_C6_RIM_RATE | fixed03 | 0.03 | 19 | 2 | 0.0967 | 18.37 | 190.00 | 0.0588 | 0.1389 | 0.0588 | 0.1389 | 0.0789 |
| F3 | U_C8_MKT_DISP | fixed03 | 0.03 | 8 | 2 | -0.0898 | -7.18 | 80.00 | -1.0368 | 0.2259 | -1.0368 | 0.2259 | 1.0000 |

## Mechanism checks
- H1 descriptive: altitude visitor YES rows=531 by season={'2024-25': 207, '2025-26': 169, '2023-24': 155}; alt+OT=61, alt+compound=314; over-rate alt=0.4444, compound=0.4490, altitude alone=0.4378, non-alt=0.4768.
- H3 mechanism: returning-on-B2B in blowouts={'n': 1830, 'mean_min_delta': 0.502683233584873, 'mean_garbage_share': 0.22717863915439812, 'mean_min': 14.803825136612021}; healthy B2B in blowouts={'n': 3676, 'mean_min_delta': -0.47928530407447706, 'mean_garbage_share': 0.24613874851658396, 'mean_min': 23.404243743199128}; returning B2B non-blowout={'n': 2392, 'mean_min_delta': 0.9205768567181611, 'mean_garbage_share': 0.03788885746414205, 'mean_min': 18.36663879598662}; healthy non-B2B blowout={'n': 16419, 'mean_min_delta': -0.9602461385715543, 'mean_garbage_share': 0.24370456593085454, 'mean_min': 23.12095742737073}.
- H4 mechanism: returning home rest>=2 rows=8752; high coach-shorteners n=4380 mean min-delta=-0.7809; low n=4372 mean min-delta=-0.7209; corr=-0.0101.
- H2 game-level OLS log(Q1 total) / log(full-game total), 2025-26 chronological 60/40 split and 2026-27 frozen fit:
  - H2_2526: n=1231 train=715 test=516 early_tip=74 east_early=20; Q1 east_early coef=-0.0458 se=0.0575 p=0.4259 q_BH_gid=1.0000; full-game east_early coef=0.0297 p=0.3625; Q1 RMSE full=0.1478 vs reduced=0.1476; full-game RMSE full=0.0860 vs reduced=0.0850; group means={'east_early_n': 20, 'east_early_q1_mean': 56.7, 'east_early_final_mean': 233.7, 'other_n': 1211, 'other_q1_mean': 58.74649050371594, 'other_final_mean': 231.1535920726672}.
  - H2_2627: n=342 train=1231 test=342 early_tip=10 east_early=3; Q1 east_early coef=-0.0717 se=0.0395 p=0.0694 q_BH_gid=1.0000; full-game east_early coef=0.0169 p=0.4525; Q1 RMSE full=0.1526 vs reduced=0.1527; full-game RMSE full=0.0829 vs reduced=0.0828; group means={'east_early_n': 3, 'east_early_q1_mean': 54.0, 'east_early_final_mean': 215.66666666666666, 'other_n': 339, 'other_q1_mean': 56.15339233038348, 'other_final_mean': 226.2566371681416}.

## PBP-conditional candidates (supplementary 2025-26 chronological split; F1/F2 not trainable due to PBP coverage)
| Fold | Variant | n | Brier model | Brier market | dBrier | dBrier vs parent | dLL | CI date lo | CI date hi | q BH gid |
|---|---|---|---|---|---|---|---|---|---|---|
| F2_PBP_SUPP_2526 | PARENT | 8798 | 0.2457 | 0.2455 | 0.0002 | 0.0000 | 0.0004 | -0.0004 | 0.0008 | 1.0000 |
| F2_PBP_SUPP_2526 | PARENT_PBP_C7 | 8798 | 0.2457 | 0.2455 | 0.0002 | 0.0000 | 0.0004 | -0.0004 | 0.0008 | 1.0000 |
| F2_PBP_SUPP_2526 | PARENT_PBP_C9 | 8798 | 0.2457 | 0.2455 | 0.0002 | 0.0000 | 0.0004 | -0.0004 | 0.0008 | 1.0000 |
| F2_PBP_SUPP_2526 | PARENT_PBP_C7C9 | 8798 | 0.2457 | 0.2455 | 0.0002 | 0.0000 | 0.0004 | -0.0004 | 0.0008 | 1.0000 |

## Multiplicity and verdict reasoning
- Tests: Brier cells=49, ROI rows=75, H2 tests=4; BH/Holm computed across cells and H2 for prediction p-values, and across ROI rows and H2 for ROI p-values. Passing score variants=[], passing ROI variants=[].
- EDGE requires beat market and parent in both F1/F2, fee-adjusted ROI>0 with both cluster CI lowers>0 (>=50 bets) in both folds, and BH/Holm q<=0.05. DEPLOYABLE FIX requires significant predictive/risk improvement without profitable ROI. Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- Strongest counterargument: altitude/travel/B2B effects are tiny relative to market; H1 altitude visitor sample is small and clustered in few games; H2 second-half/2026-27 Q1 OLS cells have low power; H3/H4 mechanism differences are descriptive and can reflect selection/minutes confounding; BH/Holm correction across all candidates makes isolated p<0.05 cells non-significant.

## Frozen evaluator / blind recompute
- frozen_evaluator ran=True rc=0 preds_rows=4978 variant=F3_KXNBA_PARENT metrics={'n': 4978, 'brier': 0.17754553551846983, 'brier_model': 0.17754553551846983, 'brier_market': 0.1775899758939333, 'brier_skill_vs_market': 0.00025024146345975495, 'log_loss': 0.5366928980562982, 'ece_10bin': 0.018031939278423118, 'roi_pre_fee': -0.04888397080458249, 'roi_post_fee': -0.08973788055285128, 'hit_rate': 0.4204499799116111, 'p_value_roi_post_fee_le0': 1.0}; blind_recompute={'result': 'PROMOTE_OK', 'label_sanity': 'OK', 'label_sanity_code': None, 'label_check': {'label_sanity': 'OK', 'label_sanity_code': None, 'promotion': None, 'n': 4978, 'checked': True, 'corr': 0.521444678377632, 'brier': 0.1775899758939333, 'brier_inverse': 0.4560913820811572, 'std_p_mkt': 0.24906154844617756, 'diagnostic': 'label sanity OK: n=4978, corr(p_mkt, y)=0.521445, brier(p_mkt, y)=0.177590, brier(1 - p_mkt, y)=0.456091', 'groups': []}, 'reproduction_ok': True, 'promotion_edge': 'PASS', 'brier_skill_vs_market': 0.00025024146345975495, 'tol': 0.01, 'n_recomputed': 4978, 'split': {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-23)']}, 'comparisons': [{'claim_path': 'n', 'metric': 'n', 'claimed_raw': 4978, 'claimed': 4978.0, 'units': 'count', 'recomputed': 4978, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'brier', 'metric': 'brier', 'claimed_raw': 0.17754553551846983, 'claimed': 0.17754553551846983, 'units': 'fraction', 'recomputed': 0.17754553551846983, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'log_loss', 'metric': 'log_loss', 'claimed_raw': 0.5366928980562982, 'claimed': 0.5366928980562982, 'units': 'fraction', 'recomputed': 0.5366928980562982, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'roi_post_fee', 'metric': 'roi_post_fee', 'claimed_raw': -0.08973788055285128, 'claimed': -0.08973788055285128, 'units': 'fraction', 'recomputed': -0.08973788055285128, 'diff': 0.0, 'status': 'MATCH'}], 'blocks': [], 'notes': ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], 'edge_notes': [], 'recomputed': {'harness_version': 'frozen_evaluator/1.0.1', 'n': 4978, 'columns_used': {'date': 'date', 'outcome': 'outcome', 'p_market': 'p_market', 'p_model': 'p_model', 'split': 'split', 'group': 'gid'}, 'hit_rate': 0.4204499799116111, 'hit_rate_wilson95': [0.4068037614657892, 0.4342188791488154], 'prob_source': 'p_model', 'n_prob': 4978, 'brier': 0.17754553551846983, 'log_loss': 0.5366928980562982, 'ece_10bin': 0.018031939278423118, 'brier_model': 0.17754553551846983, 'brier_market': 0.1775899758939333, 'brier_skill_vs_market': 0.00025024146345975495, 'log_loss_market': 0.5368657222766591, 'stake': 'flat_$1', 'liquidity_default': 'taker', 'fee_series_default': 'standard', 'n_priced': 4978, 'fees_total_usd': 223.42000000000002, 'capital_pre_fee_usd': 4978.0, 'pnl_pre_fee_usd': -243.34440666521164, 'pnl_post_fee_usd': -466.7644066652117, 'roi_pre_fee': -0.04888397080458249, 'roi_post_fee': -0.08973788055285128, 'roi_one_contract_pre_fee': -0.02369168621926588, 'roi_one_contract_post_fee': -0.06342991386061084, 'roi_post_fee_boot95_row': [-0.13102936571769963, -0.04785333816270952], 'p_value_roi_post_fee_le0_row': 1.0, 'roi_post_fee_boot95_cluster': [-0.1352298250177988, -0.046753004003531634], 'cluster_col': 'gid', 'n_clusters': 104, 'n_effective_cluster': 102.42916900896134, 'p_value_roi_post_fee_le0': 1.0, 'dates_unparseable': 0, 'date_min': '2026-12-03 00:00:00+00:00', 'date_max': '2026-12-23 00:00:00+00:00', 'dropped_rows': {'outcome_missing': 0, 'price_invalid': 0}}, 'harness_version': 'frozen_evaluator/1.0.1'}; error=None.

## Files / reproducibility
- Script: `research/freebuff_runs/fbq762_env_b2b_altitude_travel_blowout_load.py` (local numpy/pandas/duckdb; compact logs only).
- Inputs read-only: fs_nba_base.parquet, fs_parlay_legs.parquet (audit only), fbq491_work/box_all.pkl, data/nba_factors/player_features.pkl, data/nba_factors/team_games.pkl, data/nba_factors/summary_slim/*.json, data/raw/nba_v2/summary/*.json, research/ideas/data_dig/clean/nba_espn_pbp_2026-10-21_2026-11-30.parquet, research/model_continuous/quote_time_log/log/*.parquet, research/forward_tracker/results.jsonl, data/odds_hist.db?mode=ro.
- Temporary work prediction dumps were deleted; only compact eval JSON, markdown report, script and required compact OOS predictions CSV remain.
