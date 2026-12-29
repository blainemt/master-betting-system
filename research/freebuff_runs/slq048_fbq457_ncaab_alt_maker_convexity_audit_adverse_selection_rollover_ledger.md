# SLQ-048: Forensic Audit & Execution-Architecture Stress Test of FBQ-457 NCAAB Alt-Line Maker Convexity EDGE (`A_alt_convx_yes`, +33.0% ROI)

- **Verdict:** `NO EDGE` | confidence: **moderate** on reproduction, **low** on stability/edge certification (10 ET dates, 62 fills), **high** on TOO_SHORT gate failure.
- **Seed/B:** seed=480482026, cell bootstrap B=2000, architecture paired circular block B=2000 (block=2).
- **Metadata (XRES-031):** train_seasons=['2023-24', '2024-25', '2025-26']; test_seasons=['F3-Dec-2026']; date_min=2026-12-08; date_max=2026-12-21; n_days=10; n=428; n_fills=62; n_excl_nov28_29=0; full F3 coverage gate=True.

## Strongest Counterargument (tested head-on first)
The +33.0% maker fill-conditional ROI reproduces exactly (428 posted, 62 fills, fill_rate 0.1449, adv_vs_all +13.75pp, ROI +33.00%) and is not a single-date artifact in point estimate: leave-one-ET-date-out ROI ranges from +25.0% to +42.4% (median +34.7%). But it fails the hard stability gates: the date-clustered 95% CI stays strictly >0 in only 4/10 LODO exclusions; excluding the top-2 P&L dates leaves 46 fills with ROI +15.8% and date 95% CI [-15.3%, +40.6%]. The shadow panel covers only 10 ET dates (n_days < 14 -> TOO_SHORT) and 62 fills; the broader quote_time_log horizon stress over 17 ET dates does not confirm positive passive-bid selection: hold-to-tip bid T-180m ROI -3.2% (n_fills=199), T-120m ROI +1.4% (n_fills=162), T-60m ROI -2.4% (n_fills=97), T-30m ROI +63.0% (n_fills=3); T-180/T-120/T-60 date CIs span zero and T-30 has only 3 fills (TOO_SHORT/LOW_N_FILLS). Under full-grid multiplicity the base cell has exact Holm q=1.000 and BH q=0.315 across 110 tests (Holm<=0.05 count=0). Finally, 55/62 fills occur at 1c spreads; raw marketable bid+1c touches have 354 fills, adv +0.32pp and ROI +4.40%, so the signal is genuine only in the rare passive-bid fill mode, which is too short and too narrow to promote.

## 1. Reproduction of FBQ-457 `A_alt_convx_yes` Maker Cell
| variant | n | n_fills | fill_rate | y_all | y_fill | adv_vs_all (pp) | ROI_fill | 95% CI gid | 95% CI date | p_date | q_BH | q_Holm | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bid | 428 | 62 | 0.1449 | 0.5561 | 0.6935 | 13.75 | 33.00% | [7.5%, 56.1%] | [0.1%, 59.0%] | 0.0510 | 0.3148 | 1.0000 | TOO_SHORT |
| bid1c | 428 | 103 | 0.2407 | 0.5561 | 0.6311 | 7.50 | 21.40% | [0.0%, 40.2%] | [-6.5%, 48.5%] | 0.1339 | 0.5860 | 1.0000 | TOO_SHORT,CI_DATE_SPANS_ZERO |
| raw_bid1c_touch | 428 | 354 | 0.8271 | 0.5561 | 0.5593 | 0.32 | 4.40% | [-6.8%, 15.7%] | [-3.1%, 9.6%] | 0.2199 | 0.8551 | 1.0000 | TOO_SHORT,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |

- Reproduction check vs FBQ-457 reported values: diff n=0, n_fills=1.319999995530452e-06, fill_rate=+0.0000pp, y_all=-0.0000pp, y_fill=-0.0000pp, adv=+0.0000pp, ROI=+0.0000pp -> match_within_0.5pp=True.
- `bid1c` passive-cap check: sum diff fill_rate=-0.0000pp, ROI=+0.0000pp -> True.
- Note: `raw_bid1c_touch` is `L=bid+1c` with NO passive cap; when spread=1c this is at the ask (a marketable touch, not passive). It has a much higher fill rate but collapses y_fill and ROI; this is the requested separation of passive fills from marketable touches.

## 2. Forensic Stability Diagnostics
### 2.1 Leave-one-ET-date-out jackknife & top-2-date exclusion
- Full cell ROI=33.00% (n_fills=62), date-clustered 95% CI [0.1%, 59.0%].
- LODO ROI min/median/max = 24.96% / 34.70% / 42.42%.
- Date-clustered 95% CI stays strictly > 0 in **4/10** LODO exclusions (min CI lower bound -7.49%).
- Excluding top-2 P&L dates ['2026-12-18', '2026-12-12']: n_fills=46, ROI=15.85%, date 95% CI [-15.3%, 40.6%].

| ET date | posted | fills | wins | y_fill | ROI_fill |
|---|---|---|---|---|---|
| 2026-12-08 | 43 | 4 | 2 | 0.500 | -16.3% |
| 2026-12-09 | 32 | 2 | 1 | 0.500 | -13.8% |
| 2026-12-10 | 20 | 6 | 3 | 0.500 | 3.8% |
| 2026-12-11 | 24 | 7 | 4 | 0.571 | 17.3% |
| 2026-12-12 | 84 | 9 | 8 | 0.889 | 72.4% |
| 2026-12-13 | 49 | 7 | 5 | 0.714 | 21.7% |
| 2026-12-16 | 57 | 6 | 1 | 0.167 | -64.8% |
| 2026-12-17 | 25 | 5 | 5 | 1.000 | 81.8% |
| 2026-12-18 | 40 | 7 | 7 | 1.000 | 98.9% |
| 2026-12-21 | 54 | 9 | 7 | 0.778 | 51.5% |

### 2.2 Market & rung decomposition (fixed pre-registered cutoffs; OOS quartile sensitivity)
| cell | n | n_fills | fill_rate | y_fill | adv (pp) | ROI_fill | 95% CI gid | p_date | q_BH | flags |
|---|---|---|---|---|---|---|---|---|---|---|
| market=KXNCAAMBSPREAD | 198 | 24 | 0.121 | 0.708 | 20.33 | 46.9% | [3.9%, 85.8%] | 0.0830 | 0.4355 | TOO_SHORT,LOW_N_FILLS,CI_DATE_SPANS_ZERO |
| market=KXNCAAMBTOTAL | 230 | 38 | 0.165 | 0.684 | 8.42 | 25.2% | [-10.9%, 57.6%] | 0.2349 | 0.8808 | TOO_SHORT,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| spread=1c | 313 | 55 | 0.176 | 0.673 | 12.00 | 26.1% | [-2.6%, 50.1%] | 0.1299 | 0.5860 | TOO_SHORT,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| spread=2c | 102 | 7 | 0.069 | 0.857 | 29.83 | 101.3% | [28.2%, 153.2%] | 0.0110 | 0.2099 | TOO_SHORT,LOW_N_FILLS |
| spread=3-5c | 13 | 0 | 0.000 | - | 0.00 | -% | - | - | - | TOO_SHORT,LOW_N_FILLS,NO_FILLS |
| spread=1-2c | 415 | 62 | 0.149 | 0.694 | 13.93 | 33.0% | [5.1%, 57.0%] | 0.0470 | 0.3083 | TOO_SHORT |
| price=20-45c | 160 | 23 | 0.144 | 0.609 | 18.99 | 48.1% | [-6.4%, 100.0%] | 0.1859 | 0.7808 | TOO_SHORT,LOW_N_FILLS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| price=45-65c | 261 | 39 | 0.149 | 0.744 | 11.14 | 26.7% | [1.9%, 48.7%] | 0.0120 | 0.2099 | TOO_SHORT |
| price=65-85c | 7 | 0 | 0.000 | - | 0.00 | -% | - | - | - | TOO_SHORT,LOW_N_FILLS,NO_FILLS |
| price=35-65c_all | 428 | 62 | 0.145 | 0.694 | 13.75 | 33.0% | [6.3%, 57.8%] | 0.0360 | 0.2729 | TOO_SHORT |
| alt_dist=2 | 114 | 17 | 0.149 | 0.588 | 8.82 | 14.7% | [-26.3%, 57.6%] | 0.3868 | 0.9262 | TOO_SHORT,LOW_N_FILLS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| alt_dist=3-4 | 199 | 37 | 0.186 | 0.703 | 15.50 | 31.3% | [0.2%, 58.6%] | 0.1229 | 0.5860 | TOO_SHORT,CI_DATE_SPANS_ZERO |
| alt_dist=5-8 | 113 | 8 | 0.071 | 0.875 | 23.78 | 83.7% | [30.4%, 143.9%] | 0.0010 | 0.0273 | TOO_SHORT,LOW_N_FILLS |
| alt_dist=>8 | 2 | 0 | 0.000 | - | 0.00 | -% | - | - | - | TOO_SHORT,LOW_N_FILLS,NO_FILLS |
| alt_dist_oos_q1 | 48 | 9 | 0.188 | 0.667 | 14.58 | 34.8% | [-18.3%, 94.8%] | 0.0010 | 0.0273 | TOO_SHORT,LOW_N_FILLS,CI_GID_SPANS_ZERO |
| alt_dist_oos_q2 | 46 | 8 | 0.174 | 0.625 | 8.15 | 27.6% | [-43.2%, 91.4%] | 0.6834 | 1.0000 | TOO_SHORT,LOW_N_FILLS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| alt_dist_oos_q3 | 65 | 10 | 0.154 | 0.900 | 30.00 | 67.9% | [17.1%, 115.1%] | 0.0790 | 0.4355 | TOO_SHORT,LOW_N_FILLS,CI_DATE_SPANS_ZERO |
| alt_dist_oos_q4 | 17 | 0 | 0.000 | - | 0.00 | -% | - | - | - | TOO_SHORT,LOW_N_FILLS,NO_FILLS |
- OOS quartile cutoffs fit strictly on ET dates <= 2026-12-12: [2.0, 3.0, 5.0] then applied to ET dates >= 2026-12-16.

### 2.3 Entry-horizon & cancel-window stress (`quote_time_log`)
- Quote rows loaded: 97,803; entry bins=[[180, 140, 240], [120, 95, 140], [60, 45, 95], [30, 15, 45]]; cancel windows (min)=[0, 15, 30]; quote snapshots are ~20-35 min apart so fill rates are conservative vs raw shadow quotes.
| cell | n | n_fills | fill_rate | y_fill | adv (pp) | ROI_fill | 95% CI date | p_date | q_BH | flags |
|---|---|---|---|---|---|---|---|---|---|---|
| entry=180|cancel=30|bid | 760 | 147 | 0.193 | 0.490 | -3.39 | -4.7% | [-18.2%, 12.2%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=180|cancel=30|bid1c_passive | 760 | 242 | 0.318 | 0.488 | -3.61 | -3.9% | [-14.8%, 10.0%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=180|cancel=30|raw_bid1c_touch | 760 | 552 | 0.726 | 0.511 | -1.28 | -2.1% | [-9.8%, 7.9%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=180|cancel=15|bid | 760 | 199 | 0.262 | 0.497 | -2.62 | -3.2% | [-15.4%, 13.2%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=180|cancel=15|bid1c_passive | 760 | 286 | 0.376 | 0.503 | -2.02 | -1.8% | [-13.0%, 13.3%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=180|cancel=15|raw_bid1c_touch | 760 | 575 | 0.757 | 0.511 | -1.24 | -2.3% | [-10.0%, 8.4%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=180|cancel=tip|bid | 760 | 199 | 0.262 | 0.497 | -2.62 | -3.2% | [-14.5%, 13.7%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=180|cancel=tip|bid1c_passive | 760 | 286 | 0.376 | 0.503 | -2.02 | -1.8% | [-13.6%, 13.1%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=180|cancel=tip|raw_bid1c_touch | 760 | 575 | 0.757 | 0.511 | -1.24 | -2.3% | [-10.8%, 8.5%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=120|cancel=30|bid | 776 | 96 | 0.124 | 0.531 | -0.10 | 1.5% | [-16.9%, 26.6%] | 0.8666 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=120|cancel=30|bid1c_passive | 776 | 154 | 0.198 | 0.519 | -1.27 | -0.3% | [-14.0%, 16.2%] | 0.9765 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=120|cancel=30|raw_bid1c_touch | 776 | 536 | 0.691 | 0.541 | 0.88 | 3.7% | [-4.1%, 14.5%] | 0.3688 | 0.9262 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=120|cancel=15|bid | 776 | 162 | 0.209 | 0.531 | -0.14 | 1.4% | [-15.1%, 18.2%] | 0.8656 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=120|cancel=15|bid1c_passive | 776 | 227 | 0.293 | 0.524 | -0.80 | 0.2% | [-13.5%, 13.9%] | 0.9655 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=120|cancel=15|raw_bid1c_touch | 776 | 572 | 0.737 | 0.535 | 0.27 | 2.5% | [-5.1%, 11.5%] | 0.5397 | 0.9262 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=120|cancel=tip|bid | 776 | 162 | 0.209 | 0.531 | -0.14 | 1.4% | [-15.3%, 19.0%] | 0.8646 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=120|cancel=tip|bid1c_passive | 776 | 227 | 0.293 | 0.524 | -0.80 | 0.2% | [-12.5%, 15.1%] | 0.9755 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=120|cancel=tip|raw_bid1c_touch | 776 | 572 | 0.737 | 0.535 | 0.27 | 2.5% | [-4.4%, 11.4%] | 0.5277 | 0.9262 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=60|cancel=30|bid | 805 | 3 | 0.004 | 0.333 | -20.21 | -46.5% | [-100.0%, 58.7%] | 1.0000 | 1.0000 | LOW_N_FILLS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=60|cancel=30|bid1c_passive | 805 | 4 | 0.005 | 0.500 | -3.54 | -20.0% | [-46.5%, 58.7%] | 1.0000 | 1.0000 | LOW_N_FILLS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=60|cancel=30|raw_bid1c_touch | 805 | 24 | 0.030 | 0.542 | 0.63 | -0.7% | [-100.0%, 80.2%] | 1.0000 | 1.0000 | LOW_N_FILLS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=60|cancel=15|bid | 805 | 97 | 0.120 | 0.505 | -3.02 | -2.4% | [-24.9%, 19.5%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=60|cancel=15|bid1c_passive | 805 | 159 | 0.198 | 0.503 | -3.23 | -4.1% | [-17.0%, 14.1%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=60|cancel=15|raw_bid1c_touch | 805 | 506 | 0.629 | 0.524 | -1.17 | -0.6% | [-8.6%, 9.5%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=60|cancel=tip|bid | 805 | 97 | 0.120 | 0.505 | -3.02 | -2.4% | [-25.2%, 20.6%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=60|cancel=tip|bid1c_passive | 805 | 159 | 0.198 | 0.503 | -3.23 | -4.1% | [-18.2%, 12.2%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=60|cancel=tip|raw_bid1c_touch | 805 | 507 | 0.630 | 0.523 | -1.27 | -0.8% | [-9.2%, 9.2%] | 1.0000 | 1.0000 | CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=30|cancel=15|bid | 21 | 3 | 0.143 | 1.000 | 57.14 | 63.0% | [56.2%, 66.7%] | 0.0010 | 0.0273 | TOO_SHORT,LOW_N_FILLS |
| entry=30|cancel=15|bid1c_passive | 21 | 5 | 0.238 | 0.600 | 17.14 | 6.8% | [-37.9%, 66.7%] | 0.7341 | 1.0000 | TOO_SHORT,LOW_N_FILLS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=30|cancel=15|raw_bid1c_touch | 21 | 15 | 0.714 | 0.400 | -2.86 | -28.6% | [-54.5%, 65.7%] | 1.0000 | 1.0000 | TOO_SHORT,LOW_N_FILLS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=30|cancel=tip|bid | 21 | 3 | 0.143 | 1.000 | 57.14 | 63.0% | [56.2%, 66.7%] | 0.0010 | 0.0273 | TOO_SHORT,LOW_N_FILLS |
| entry=30|cancel=tip|bid1c_passive | 21 | 5 | 0.238 | 0.600 | 17.14 | 6.8% | [-37.9%, 66.7%] | 0.7639 | 1.0000 | TOO_SHORT,LOW_N_FILLS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| entry=30|cancel=tip|raw_bid1c_touch | 21 | 17 | 0.810 | 0.412 | -1.68 | -25.4% | [-100.0%, 81.0%] | 1.0000 | 1.0000 | TOO_SHORT,LOW_N_FILLS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |

- Spread=1c passive vs marketable separation at hold-to-tip:
| entry target | spread=1c posted | passive bid fills | passive bid1c fills | raw bid+1c touch fills | spread>1c posted | passive bid fills | passive bid1c fills | raw touch fills |
|---|---|---|---|---|---|---|---|---|
| T-180m | 465 | 137 | 137 | 426 | 295 | 62 | 149 | 149 |
| T-120m | 525 | 122 | 122 | 467 | 251 | 40 | 105 | 105 |
| T-60m | 569 | 84 | 84 | 432 | 236 | 13 | 75 | 75 |
| T-30m | 16 | 3 | 3 | 15 | 5 | 0 | 2 | 2 |

| shadow-overlap reconciliation cell | n | n_fills | fill_rate | y_fill | adv (pp) | ROI_fill | flags |
|---|---|---|---|---|---|---|---|
| shadow_overlap|entry=180|cancel=tip|bid | 381 | 83 | 0.218 | 0.566 | 2.30 | 9.8% | TOO_SHORT,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| shadow_overlap|entry=180|cancel=tip|raw_bid1c_touch | 381 | 284 | 0.745 | 0.563 | 2.01 | 6.5% | TOO_SHORT,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| shadow_overlap|entry=120|cancel=tip|bid | 390 | 74 | 0.190 | 0.527 | -1.91 | 3.3% | TOO_SHORT,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| shadow_overlap|entry=120|cancel=tip|raw_bid1c_touch | 390 | 287 | 0.736 | 0.571 | 2.53 | 8.4% | TOO_SHORT,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| shadow_overlap|entry=60|cancel=tip|bid | 410 | 46 | 0.112 | 0.478 | -8.03 | -5.7% | TOO_SHORT,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| shadow_overlap|entry=60|cancel=tip|raw_bid1c_touch | 410 | 248 | 0.605 | 0.573 | 1.40 | 7.6% | TOO_SHORT,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |
| shadow_overlap|entry=30|cancel=tip|bid | 11 | 0 | 0.000 | - | 0.00 | -% | TOO_SHORT,LOW_N_FILLS,NO_FILLS |
| shadow_overlap|entry=30|cancel=tip|raw_bid1c_touch | 11 | 9 | 0.818 | 0.222 | -5.05 | -60.9% | TOO_SHORT,LOW_N_FILLS,CI_DATE_SPANS_ZERO,CI_GID_SPANS_ZERO |

## 3. Ticket Architecture & Discrete $1 Compounding (B0 in {$10,$25,$50,$100})
- Signals: {'n_dates': 10, 'dates': ['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'], 'block_len': 2, 'B': 2000, 'maker_filled': 62, 'hybrid_active': 249, 'kelly_active': 40, 'maker_filled_early': 28, 'maker_filled_late': 34, 'fallback_taker': 187}; strategy definitions: {'maker_singles': '1 contract per filled order; all date orders funded from date-start bankroll; no intraday recycling.', 'rollover_2stage': '1 contract per filled order; early ET wave (tip hour<19) settles and entire resulting bankroll rolls into late ET wave (tip hour>=19).', 'hybrid_fallback': 'maker passive fills at L_bid; unfilled orders fall back to taker at real shadow ask only when model_p_yes - ask > taker_fee + $0.03; 1 contract per order.', 'kelly': 'fractional Kelly f*(p-c)/(1-c)*bankroll, integer contracts floor with minimum 1 contract on positive-edge affordable orders, max cap in {1,2,3} contracts/game; maker fills only.'}
- Paired circular block bootstrap over ET dates (block=2, B=2000); ruin = min bankroll over path < $1.00; cash benchmark: constant wealth, log-growth 0, Sharpe convention 0.
| strategy | f | cap | B0 | n_fills | P(ruin) | P(2x) | median terminal $ | delta log-growth vs cash | delta Sharpe vs cash | p | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|
| maker_singles | - | - | 10 | 62 | 0.000 | 0.527 | 20.34 | 0.07100 | 0.638 | 0.0390 | TOO_SHORT |
| rollover_2stage | - | - | 10 | 62 | 0.000 | 0.527 | 20.34 | 0.07100 | 0.638 | 0.0390 | TOO_SHORT |
| hybrid_fallback | - | - | 10 | 249 | 0.013 | 0.131 | 10.39 | 0.00383 | 0.156 | 0.9565 | TOO_SHORT |
| kelly | 0.1 | 1 | 10 | 40 | 0.000 | 0.000 | 11.71 | 0.01579 | 0.274 | 0.5467 | TOO_SHORT |
| kelly | 0.1 | 3 | 10 | 40 | 0.001 | 0.106 | 14.26 | 0.03549 | 0.384 | 0.3308 | TOO_SHORT |
| kelly | 0.25 | 1 | 10 | 40 | 0.000 | 0.000 | 11.71 | 0.01579 | 0.274 | 0.5467 | TOO_SHORT |
| kelly | 0.25 | 3 | 10 | 40 | 0.005 | 0.108 | 12.42 | 0.02167 | 0.230 | 0.6737 | TOO_SHORT |
| kelly | 0.5 | 1 | 10 | 40 | 0.000 | 0.000 | 11.71 | 0.01579 | 0.274 | 0.5467 | TOO_SHORT |
| kelly | 0.5 | 3 | 10 | 40 | 0.038 | 0.233 | 14.07 | 0.03415 | 0.310 | 0.6547 | TOO_SHORT |
| maker_singles | - | - | 25 | 62 | 0.000 | 0.003 | 35.34 | 0.03461 | 0.644 | 0.0390 | TOO_SHORT |
| rollover_2stage | - | - | 25 | 62 | 0.000 | 0.003 | 35.34 | 0.03461 | 0.644 | 0.0390 | TOO_SHORT |
| hybrid_fallback | - | - | 25 | 249 | 0.000 | 0.002 | 27.14 | 0.00819 | 0.136 | 0.7766 | TOO_SHORT |
| kelly | 0.1 | 1 | 25 | 40 | 0.000 | 0.000 | 26.71 | 0.00662 | 0.251 | 0.5477 | TOO_SHORT |
| kelly | 0.1 | 3 | 25 | 40 | 0.000 | 0.000 | 27.13 | 0.00818 | 0.166 | 0.7166 | TOO_SHORT |
| kelly | 0.25 | 1 | 25 | 40 | 0.000 | 0.000 | 26.71 | 0.00662 | 0.251 | 0.5477 | TOO_SHORT |
| kelly | 0.25 | 3 | 25 | 40 | 0.000 | 0.003 | 29.90 | 0.01790 | 0.272 | 0.5417 | TOO_SHORT |
| kelly | 0.5 | 1 | 25 | 40 | 0.000 | 0.000 | 26.71 | 0.00662 | 0.251 | 0.5477 | TOO_SHORT |
| kelly | 0.5 | 3 | 25 | 40 | 0.000 | 0.003 | 30.13 | 0.01866 | 0.280 | 0.5447 | TOO_SHORT |
| maker_singles | - | - | 50 | 62 | 0.000 | 0.000 | 60.34 | 0.01880 | 0.644 | 0.0390 | TOO_SHORT |
| rollover_2stage | - | - | 50 | 62 | 0.000 | 0.000 | 60.34 | 0.01880 | 0.644 | 0.0390 | TOO_SHORT |
| hybrid_fallback | - | - | 50 | 249 | 0.000 | 0.000 | 52.45 | 0.00477 | 0.125 | 0.7346 | TOO_SHORT |
| kelly | 0.1 | 1 | 50 | 40 | 0.000 | 0.000 | 51.71 | 0.00336 | 0.242 | 0.5477 | TOO_SHORT |
| kelly | 0.1 | 3 | 50 | 40 | 0.000 | 0.000 | 55.50 | 0.01044 | 0.300 | 0.4818 | TOO_SHORT |
| kelly | 0.25 | 1 | 50 | 40 | 0.000 | 0.000 | 51.71 | 0.00336 | 0.242 | 0.5477 | TOO_SHORT |
| kelly | 0.25 | 3 | 50 | 40 | 0.000 | 0.000 | 55.13 | 0.00977 | 0.260 | 0.5457 | TOO_SHORT |
| kelly | 0.5 | 1 | 50 | 40 | 0.000 | 0.000 | 51.71 | 0.00336 | 0.242 | 0.5477 | TOO_SHORT |
| kelly | 0.5 | 3 | 50 | 40 | 0.000 | 0.000 | 55.13 | 0.00977 | 0.260 | 0.5457 | TOO_SHORT |
| maker_singles | - | - | 100 | 62 | 0.000 | 0.000 | 110.34 | 0.00984 | 0.643 | 0.0390 | TOO_SHORT |
| rollover_2stage | - | - | 100 | 62 | 0.000 | 0.000 | 110.34 | 0.00984 | 0.643 | 0.0390 | TOO_SHORT |
| hybrid_fallback | - | - | 100 | 249 | 0.000 | 0.000 | 102.44 | 0.00242 | 0.115 | 0.7366 | TOO_SHORT |
| kelly | 0.1 | 1 | 100 | 40 | 0.000 | 0.000 | 101.71 | 0.00170 | 0.239 | 0.5427 | TOO_SHORT |
| kelly | 0.1 | 3 | 100 | 40 | 0.000 | 0.000 | 105.13 | 0.00500 | 0.248 | 0.5427 | TOO_SHORT |
| kelly | 0.25 | 1 | 100 | 40 | 0.000 | 0.000 | 101.71 | 0.00170 | 0.239 | 0.5427 | TOO_SHORT |
| kelly | 0.25 | 3 | 100 | 40 | 0.000 | 0.000 | 105.13 | 0.00500 | 0.248 | 0.5427 | TOO_SHORT |
| kelly | 0.5 | 1 | 100 | 40 | 0.000 | 0.000 | 101.71 | 0.00170 | 0.239 | 0.5427 | TOO_SHORT |
| kelly | 0.5 | 3 | 100 | 40 | 0.000 | 0.000 | 105.13 | 0.00500 | 0.248 | 0.5427 | TOO_SHORT |
- Cash benchmark: terminal=B0, log-growth=0, Sharpe=0 (0/0 convention), P(ruin)=0, P(2x)=0. Full Kelly grid (caps 1,2,3 x f 0.10/0.25/0.50 x B0 4) and paired-vs-maker-singles deltas are in the JSON (`architecture.cells`).
- Paired vs maker singles (B0=$10): hybrid fallback delta log-growth=-0.0618 (95% CI [-0.2237, -0.0053]), P(hybrid beats maker singles on terminal)=0.0120 -> hybrid is strictly worse.
- `rollover_2stage` is numerically identical to `maker_singles` at every B0 because the per-date capital constraint never binds with 1 contract/order (max 9 fills/day x ~$0.52 = $4.7 < $10). `kelly` uses only the 40/62 filled orders with model_p_yes > cost (model filter) and, at cap=1, quantization collapses all f values to 1 contract/game; cap=3 differentiates but still trails maker singles on median terminal wealth.

## 4. Break-Even Fill-Rate / Adverse-Selection Frontier
- Base maker cell mean filled cost c_bar=0.5215; observed y_fill=0.6935 vs y_all=0.5561; adv=+13.75pp.
- Analytic break-even: y_fill* = c_bar = **0.5215**; break-even adverse selection adv* = c_bar - y_all = **-3.46pp**.
- Observed cushion: y_fill is **+17.21pp** above break-even; adv is **+17.21pp** above break-even adv*.
- Fill rate scales opportunity count; it cancels in fill-conditional ROI, but empirically higher fill rates come with worse adverse selection. Adverse-selection -> fill-conditional ROI (bid variant, c_bar from base cell):
| adverse selection adv (pp) | y_fill | ROI_fill |
|---|---|---|
| -20.00 | 0.3561 | -31.71% |
| -10.00 | 0.4561 | -12.54% |
| -3.46 | 0.5215 | 0.00% |
| +0.00 | 0.5561 | 6.64% |
| +5.00 | 0.6061 | 16.23% |
| +10.00 | 0.6561 | 25.82% |
| +13.75 | 0.6936 | 33.01% |
| +20.00 | 0.7561 | 44.99% |

Fill-rate frontier at observed edge (1 contract per posted order, 100 posted orders; avg posted/date=42.8):
| fill_rate | expected fills/date | expected P&L per 100 postings at adv=0 ($) | expected P&L per 100 postings at observed adv ($) | break-even adv (pp) |
|---|---|---|---|---|
| 0.050 | 2.14 | 0.17 | 0.86 | -3.46 |
| 0.100 | 4.28 | 0.35 | 1.72 | -3.46 |
| 0.145 | 6.21 | 0.50 | 2.50 | -3.46 |
| 0.200 | 8.56 | 0.69 | 3.44 | -3.46 |
| 0.300 | 12.84 | 1.04 | 5.16 | -3.46 |
- Empirical quote_time_log horizon-cell OLS (bid variant, n_cells=8): ROI_fill = -0.086*fill_rate +0.001; linear break-even fill rate = 0.016. This is descriptive across coarser snapshots, not a causal frontier.

## 5. Multiplicity Correction (full tested grid)
- tests=110 (with p=105); BH<=0.05=4; Holm<=0.05=0; TOO_SHORT flags=83; LOW_N_FILLS flags=23. Method: Exact BH + exact Holm across full tested grid; family-level exact BH/Holm also stored (Holm implemented directly because maker_fill_simulator.holm_adjust mis-orders unsorted p-values).
- Base cell: p_date=0.0510, q_BH=0.3148, q_Holm=1.0000.

## 6. Limitations
- FBQ-404 shadow fill cache covers only 10 ET dates (2026-12-08..2026-12-21), so n_days < 14 -> TOO_SHORT by hard gate.
- 62 fills in the base cell; most decomposition and horizon sub-cells have n_fills < 30 and are flagged LOW_N_FILLS.
- quote_time_log snapshots are ~20-35 min apart, so horizon fill rates understate raw high-frequency shadow fills; they are used for relative stress comparison.
- F3 Dec-2026 real-vig consensus from odds_hist.db is unavailable; real Kalshi bids/asks and real shadow quotes are used throughout; no translated_main_fair rows.
- Architecture bootstrap uses only 10 ET dates with circular block=2; ruin probability etc. are conditional on the resampled 10-date panel.
- No new model predictions were written; frozen_evaluator/blind_recompute are not applicable (audit of an existing certified cell, not a new model eval).

## 7. Artifacts
- Script: `slq048_fbq457_ncaab_alt_maker_convexity_audit.py`; JSON: `slq048_fbq457_ncaab_alt_maker_convexity_audit_adverse_selection_rollover_ledger.json`; MD: `slq048_fbq457_ncaab_alt_maker_convexity_audit_adverse_selection_rollover_ledger.md`; read-only inputs only; no new prediction dumps retained.
