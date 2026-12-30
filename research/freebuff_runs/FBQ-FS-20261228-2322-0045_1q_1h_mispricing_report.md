# FBQ-FS-20261228-2322-0045 — 1q 1h mispricing (ALL sports): new walk-forward variants, near-miss lines and inverse side

**Verdict: NO DEPLOYABLE EDGE (WATCH / forward-shadow only).** EDGE=False, DEPLOYABLE_FIX=False. Research only; no orders, bets, APIs, or live-model edits.

## 1. Hypothesis and new predeclared variants
- Family `1q_1h_mispricing` (ledger name `1q_1h_period_markets`); best prior variant `NBA 1H TEAMTOTAL YES 85-90c (MA-01)`. Prior runs (1733-0021, 1841-0030) tested high-price 85-97c cells, spread/lag conditionals, NBA team-total-vs-full-game models and exact inverse. This run proposes NEW predeclared real-ask variants on the real Kalshi early-period panel (NBA 1Q/1H, NHL 1P):
  - **N1 nearmiss_cell**: lower near-miss bands 70-75 / 75-80 / 80-85c per sport/period/mtype/side.
  - **N2 pooled_early**: cross-sport pooled early-period cells by mtype x 7 bands (70-95c) x side.
  - **N3 adjacent_strike**: ladder strikes immediately adjacent to 85-90c early legs (lower/higher strike).
  - **N4 fg_context**: NBA early TOTAL/TEAMTOTAL 85-90c split by train-only full-game consensus total context.
- Formal new variants tested: **91** (N1=29, N2=36, N3=14, N4=12). All logged in `FBQ-FS-20261228-2322-0045_1q_1h_mispricing_multiple_testing_ledger.csv`.

## 2. Data, leakage and calibration guardrails
- Source: real Kalshi pre-tip top-of-book quotes (`periods/snapshots.json` + `mk_*.json`): 79340 ticker rows, 49 ET dates (2026-11-06..2026-12-26); 61484 rows after bid-ask <=5c filter.
- ET slate dates derived from UTC close_time -> America/New_York; max date 2026-12-26; Nov 28-29 excluded; every row has quote_ts < tip_ts and 0<bid<=ask<1.
- Real asks/bids only; no `translated_main_fair`/zero-vig synthetic asks; exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; no maker-fill or ROI claim.
- 3 expanding ET-date OOS folds: F1 train<=11-30 test 12-01..12-10; F2 train<=12-10 test 12-11..12-18; F3 train<=12-18 test 12-19..12-26. All near-miss labels/selectors use train-only data.
- No protected DB opened; no model fits on future data (pure panel + train-only full-game median split).

## 3. Out-of-sample results (new variants, real asks, exact fee)
| family | variant | n_oos | dates | mean ask | hit | hit−price pp | OOS ROI | date t | fold+ | BH q | exact-inverse ROI | certified |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| nearmiss_cell | NHL|1P|TOTAL|80-85|YES | 58 | 20 | 0.833 | 0.9138 | +8.09 | +8.17% | +0.79 | 100% | 0.991 | -50.86% | False |
| pooled_early | ALL|TEAMTOTAL|85-87|YES | 97 | 23 | 0.855 | 0.9175 | +6.30 | +6.07% | +2.65 | 100% | 0.251 | -49.68% | False |
| fg_context | NBA|1Q|TOTAL|85-90|YES|fg_high | 60 | 20 | 0.871 | 0.9333 | +6.25 | +5.87% | +1.03 | 100% | 0.991 | -55.96% | False |
| fg_context | NBA|1H|TOTAL|85-90|NO|fg_high | 78 | 21 | 0.869 | 0.9231 | +5.37 | +4.93% | +2.85 | 67% | 0.251 | -48.87% | False |
| fg_context | NBA|1H|TEAMTOTAL|85-90|YES|fg_high | 118 | 23 | 0.872 | 0.9237 | +5.20 | +4.78% | +1.53 | 67% | 0.991 | -46.71% | False |
| fg_context | NBA|1H|TOTAL|85-90|YES|fg_high | 82 | 21 | 0.870 | 0.9146 | +4.41 | +3.86% | +0.13 | 67% | 0.991 | -43.77% | False |
| adjacent_strike | NBA|1H|TEAMTOTAL|lower|YES | 166 | 22 | 0.915 | 0.9578 | +4.28 | +3.52% | +0.77 | 67% | 0.991 | -57.91% | False |
| pooled_early | ALL|TEAMTOTAL|93-95|YES | 59 | 17 | 0.934 | 0.9661 | +3.24 | +2.33% | +2.68 | 67% | 0.251 | -59.36% | False |
| pooled_early | ALL|TEAMTOTAL|90-93|YES | 151 | 23 | 0.908 | 0.9338 | +2.54 | +1.64% | -0.72 | 100% | 0.991 | -44.76% | False |
| nearmiss_cell | NBA|1H|TOTAL|70-75|YES | 133 | 25 | 0.723 | 0.7519 | +2.90 | +1.40% | +0.57 | 67% | 0.991 | -19.44% | False |
| nearmiss_cell | NBA|1H|TOTAL|75-80|YES | 142 | 25 | 0.773 | 0.8028 | +3.01 | +1.31% | +0.92 | 67% | 0.991 | -24.05% | False |
| adjacent_strike | NBA|1Q|TOTAL|higher|YES | 137 | 23 | 0.804 | 0.8321 | +2.83 | +1.10% | -0.68 | 67% | 0.991 | -26.33% | False |

- **MA-01 benchmark reproduction** (`NBA 1H TEAMTOTAL 85-90c YES`, coarse band): OOS n=265, ROI +2.35%, date t=+0.27, exact inverse ROI -35.60%.
- **BH q<=0.05 formal variants:** 0 of 91; **certified gate-pass rows:** 0.

## 4. Calibration (OOS pooled early legs, exact ask/bid)
| side | band | n | mean price | hit | hit−price pp | ROI post-fee | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| YES | 70-75 | 429 | 0.719 | 0.7529 | +3.35 | +1.84% | 0.1876 |
| YES | 75-80 | 421 | 0.771 | 0.8029 | +3.17 | +1.44% | 0.1590 |
| YES | 80-85 | 541 | 0.823 | 0.8336 | +1.09 | -0.50% | 0.1386 |
| YES | 85-87 | 312 | 0.854 | 0.8590 | +0.47 | -0.62% | 0.1209 |
| YES | 87-90 | 401 | 0.880 | 0.8878 | +0.76 | -0.27% | 0.0995 |
| YES | 90-93 | 410 | 0.910 | 0.9220 | +1.20 | +0.22% | 0.0723 |
| YES | 93-95 | 257 | 0.935 | 0.9533 | +1.81 | +0.85% | 0.0450 |
| NO | 70-75 | 1104 | 0.720 | 0.6920 | -2.77 | -6.34% | 0.2130 |
| NO | 75-80 | 1063 | 0.769 | 0.7526 | -1.68 | -4.55% | 0.1863 |
| NO | 80-85 | 1109 | 0.821 | 0.8088 | -1.26 | -3.27% | 0.1551 |
| NO | 85-87 | 501 | 0.855 | 0.8523 | -0.30 | -1.49% | 0.1257 |
| NO | 87-90 | 857 | 0.881 | 0.8740 | -0.67 | -1.86% | 0.1100 |
| NO | 90-93 | 1389 | 0.915 | 0.9078 | -0.76 | -1.88% | 0.0836 |
| NO | 93-95 | 368 | 0.940 | 0.9321 | -0.79 | -1.87% | 0.0634 |

## 5. Near-miss lines, exact inverse side and walk-forward selector
- Near-miss variants (N1 lower bands + N3 adjacent ladder lines): 43 cells; mean OOS ROI -6.43%, 11/43 positive; mean exact-inverse OOS ROI -12.78%.
- Exact same-ticker inverse (YES at ask p <-> NO at 1-bid on the same contract) carries fee/spread drag; any high-vs-inverse gap is a price-band/vig effect, not a two-way mispricing.
- Strict walk-forward near-miss selector (top-8 train-only): F1 n=286 ROI -2.02% (inv -14.63%); F2 n=341 ROI -1.63% (inv -16.00%); F3 n=256 ROI -4.38% (inv -6.81%).

## 6. Multiple testing, leakage checks, disposition
- **Ledger:** 127 rows in `FBQ-FS-20261228-2322-0045_1q_1h_mispricing_multiple_testing_ledger.csv` (new formal=91, high-band reproduction=36, selector folds=3).
- Leakage checks: max et_date=2026-12-26, Nov28-29 excluded rows=0, quote_ts<tip_ts all=True, bid<=ask all=True, real ask/bid only=True, synthetic_ask_used=False.
- **Disposition:** No variant promoted. Read-only research artifact; no orders, bets, APIs, live edits or git push.

## 7. Files
- `research/freebuff_runs/FBQ-FS-20261228-2322-0045_1q_1h_mispricing_report.md` (this report)
- `research/freebuff_runs/FBQ-FS-20261228-2322-0045_1q_1h_mispricing_results.json` (consolidated results)
- `research/freebuff_runs/FBQ-FS-20261228-2322-0045_1q_1h_mispricing_multiple_testing_ledger.csv` (all variants)
- `research/freebuff_runs/fbq_fs_20261228_2322_0045_work/` (study script)
