# FBQ-FS-20261229-1846-0141 — 1q 1h mispricing (ALL sports): new walk-forward variants, near-miss lines and inverse side

**Verdict: NO DEPLOYABLE EDGE (WATCH only).** `EDGE=False`, `DEPLOYABLE_FIX=False`.
Research only. No orders, bets, trading APIs, live-model edits, DB writes, or git commit/push.

## 1. Hypothesis, audit rows and new predeclared variants
- Family `1q_1h_mispricing` (ledger name `1q_1h_period_markets`); best prior variant `NBA 1H TEAMTOTAL YES 85-90c (MA-01)`. Prior runs (1733-0021, 2322-0045 v1/v2, 0502-0054, 1534-0093, 1715-0117, 1749-0126) tested price bands 70-97c, pooled cells, adjacent strikes, opening full-game line context, parity, rest, tip slot/weekend, variance-scaling ratio, team-sum basis, open share, half-split skew, team-total ratio skew, period-sum vs opener, ladder width, home/away, strike gap, market-vs-model, ladder distance, and near-miss bands.
- **6 untested audit rows** in the family: FBQ-296 (NFL pre-kickoff), FBQ-336 (multi-stream escape), FBQ-381 (live Q3/Q4 blowout), FBQ-516 (early-period non-sqrt(t) variance scaling), FBQ-537 and SCOUT-399 (live 1H->2H). These need live in-game capture or NFL props not present in the frozen pregame period panel; out of scope. This run extends the pregame period-market branch with new context variants.
- **New predeclared real-ask variants (37 cells passed the predeclared min-n filter, from 55 possible):**
  - **R1_implied_sigma_level (8):** 85-90c legs split by train-median absolute same-game ladder-implied sigma (volatility level; prior P3 tested only the sigma ratio residual) on NBA 1H TEAMTOTAL, NBA 1H TOTAL and NBA 1Q TOTAL, both sides.
  - **R2_rung_spacing (7):** 85-90c legs split by train-median adjacent-strike spacing of the same-game period ladder (granularity; prior Q4 tested quoted bid-ask width) on NBA 1H TEAMTOTAL, NBA 1H TOTAL, NBA 1Q TOTAL and NHL 1P TOTAL, both sides.
  - **R3_nba_spread_open_ctx (12):** NBA 1H/1Q SPREAD NO 85-90c split by train-median opening full-game total, opening spread magnitude, and favourite/underdog team role (prior N5 context tested TOTAL/TEAMTOTAL only, not SPREAD).
  - **R4_nhl_full_game_ctx (7):** NHL 1P TOTAL YES and NHL 1P SPREAD NO 85-90c split by opening full-game total, spread magnitude and team role (prior context joins were NBA-only).
  - **R5_nearmiss_spread_nhl (3):** newly covered boundary near-miss cells on NBA 1H/1Q SPREAD NO 90-92 and NHL 1P SPREAD NO 90-92 (5 possible; 2 failed min-n OOS).
- Data limitation persists: the frozen Kalshi panel has `KXNBA1HTEAMTOTAL` (7,179 rows) but **no `KXNBA1QTEAMTOTAL` family** (0 rows); 1Q is tested via `KXNBA1QTOTAL` as the early-period proxy. This is a genuine data gap, not a silent substitution.

## 2. Data, leakage and guardrails
- Source: real Kalshi pre-tip top-of-book quotes (`periods/snapshots.json` + `mk_*.json`, read-only): **79,340 raw ticker rows, 49 ET dates (2026-11-06..2026-12-26)**; 61,484 rows after bid-ask <=5c filter; 58,370 early-period two-side legs (3,676 at 85-90c).
- ET slate date derived from `tip_ts` UTC -> `America/New_York` for all legs; loader-date match share = 93.5%; no raw UTC slicing.
- Full-game context uses **opening consensus lines only** (`consensus_games.parquet`): NBA join 319/328 games (97.3%); NHL join 335/335 (100%). Opening lines only; no closing-line information.
- Context coverage across 58,370 legs: opening-line context 56,876; ladder-implied sigma 27,594; rung spacing 30,274; 654 games with full-game metadata.
- Max date 2026-12-26; Nov 28-29 excluded (rows after filter = 0); `quote_ts < tip_ts` true for 100% of rows; `0 < bid <= ask < 1` true for 100% of rows; spread <=5c filter applied.
- Real asks/bids only; no `translated_main_fair`/zero-vig synthetic asks; exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; no maker-priced ROI/EDGE claim (taker ROI only, so no maker-fill simulator claim is made).
- 3 expanding ET-date OOS folds: F1 train<=11-30 / test 12-01..12-10; F2 train<=12-10 / test 12-11..12-18; F3 train<=12-18 / test 12-19..12-26 (24 OOS ET dates total; no single-date artifact).
- All split thresholds fitted on train dates <=2026-11-30 only. Train medians (R1 sigma): 1H TEAMTOTAL NO 8.303 (n=54), YES 8.235 (n=34); 1H TOTAL NO 12.456 (n=183), YES 12.402 (n=190); 1Q TOTAL NO 8.809 (n=127), YES 8.797 (n=123). R2 spacing medians: 2.0 (NBA markets), 1.0 (NHL 1P TOTAL YES). R3 opening-line medians (both 1H/1Q SPREAD NO): open_total 225.5, open_spread_size 5.5. R4 NHL medians: 1P TOTAL YES open_total 6.5, open_spread_size 1.5; 1P SPREAD NO open_total 6.5 (n=59), open_spread_size 1.5.

## 3. Out-of-sample results — new predeclared variants (real asks, exact taker fee)
Top new variants by OOS ROI (all 37 formal variants in the ledger; none BH-significant):
| family | variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | game t | BH q | exact-inverse ROI | inverse hit |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| nhl_full_game_ctx | NHL|1P|SPREAD|85-90|NO|opentotal_high | 61 | 20 | 0.875 | 0.9508 | +7.54 | +7.39% | +1.92 | +2.17 | 0.433 | -68.09% | 0.0492 |
| implied_sigma_level | NBA|1H|TEAMTOTAL|85-90|YES|sigma_high | 76 | 18 | 0.870 | 0.9079 | +3.75 | +3.12% | +2.50 | +1.47 | 0.424 | -46.28% | 0.0921 |
| nba_spread_open_ctx | NBA|1H|SPREAD|85-90|NO|opentotal_high | 156 | 21 | 0.871 | 0.9038 | +3.29 | +2.60% | +1.97 | +0.47 | 0.433 | -38.30% | 0.0962 |
| rung_spacing | NBA|1H|TEAMTOTAL|85-90|YES|spacing_wide | 265 | 24 | 0.871 | 0.9019 | +3.05 | +2.32% | -0.55 | +1.35 | 0.927 | -41.04% | 0.0981 |
| implied_sigma_level | NBA|1H|TEAMTOTAL|85-90|YES|sigma_low | 177 | 23 | 0.872 | 0.8983 | +2.62 | +1.83% | -1.07 | +0.28 | 0.927 | -37.63% | 0.1017 |
| implied_sigma_level | NBA|1H|TEAMTOTAL|85-90|NO|sigma_high | 48 | 17 | 0.871 | 0.8958 | +2.48 | +1.68% | -0.15 | +0.53 | 0.927 | -40.26% | 0.1042 |
| nba_spread_open_ctx | NBA|1H|SPREAD|85-90|NO|openspreadsize_low | 192 | 24 | 0.871 | 0.8958 | +2.47 | +1.67% | +0.29 | +0.52 | 0.927 | -33.55% | 0.1042 |
| implied_sigma_level | NBA|1Q|TOTAL|85-90|YES|sigma_low | 137 | 23 | 0.870 | 0.8905 | +2.06 | +1.20% | -0.69 | +0.35 | 0.927 | -31.73% | 0.1095 |
| rung_spacing | NBA|1Q|TOTAL|85-90|YES|spacing_wide | 137 | 23 | 0.870 | 0.8905 | +2.06 | +1.20% | -0.69 | +0.35 | 0.927 | -31.73% | 0.1095 |
| nba_spread_open_ctx | NBA|1H|SPREAD|85-90|NO|teamrole_dog | 180 | 24 | 0.872 | 0.8889 | +1.67 | +0.76% | -0.11 | -0.28 | 0.927 | -28.39% | 0.1111 |
| nearmiss_spread_nhl | NBA|1Q|SPREAD|90-92|NO|nearmiss_boundary | 133 | 23 | 0.905 | 0.9173 | +1.26 | +0.29% | +1.39 | +0.27 | 0.829 | -33.89% | 0.0827 |
| nba_spread_open_ctx | NBA|1Q|SPREAD|85-90|NO|teamrole_dog | 133 | 24 | 0.870 | 0.8797 | +0.96 | -0.04% | +0.55 | -0.06 | 0.927 | -23.26% | 0.1203 |
| rung_spacing | NBA|1H|TOTAL|85-90|NO|spacing_wide | 185 | 24 | 0.870 | 0.8757 | +0.57 | -0.49% | +0.96 | -0.24 | 0.927 | -22.77% | 0.1243 |
| nba_spread_open_ctx | NBA|1H|SPREAD|85-90|NO|teamrole_fav | 177 | 24 | 0.871 | 0.8757 | +0.47 | -0.60% | +0.88 | -0.50 | 0.927 | -20.95% | 0.1243 |
| implied_sigma_level | NBA|1H|TOTAL|85-90|NO|sigma_low | 179 | 24 | 0.870 | 0.8715 | +0.11 | -1.01% | +0.77 | -0.37 | 0.927 | -19.86% | 0.1285 |

- **All 37 formal new variants:** mean OOS ROI **-1.76%**, 11/37 positive; **BH q<=0.05: 0 of 37**; **certified gate-pass rows: 0**.
  - R1_implied_sigma_level: 8 cells, mean OOS ROI -0.52%, 4 positive, mean exact-inverse ROI -24.27%.
  - R2_rung_spacing: 7 cells, mean OOS ROI -1.93%, 2 positive, mean exact-inverse ROI -15.86%.
  - R3_nba_spread_open_ctx: 12 cells, mean OOS ROI -1.17%, 3 positive, mean exact-inverse ROI -17.56%.
  - R4_nhl_full_game_ctx: 7 cells, mean OOS ROI -4.01%, 1 positive, mean exact-inverse ROI -3.51%.
  - R5_nearmiss_spread_nhl: 3 cells, mean OOS ROI -1.79%, 1 positive, mean exact-inverse ROI -17.70%.
- **Best cells are small/fragile and fail the certification gate:**
  - `NHL|1P|SPREAD|85-90|NO|opentotal_high`: OOS n=61 / 20 dates, mean ask 0.875, hit 0.9508 (+7.54pp), ROI **+7.39%**, date t=1.92, game t=2.17, BH q=0.433, train n=39 ROI -7.73% (negative train ROI), folds 3/3 positive, exact inverse ROI -68.09%.
  - `NBA|1H|TEAMTOTAL|85-90|YES|sigma_high`: OOS n=76 / 18 dates, mean ask 0.870, hit 0.9079 (+3.75pp), ROI **+3.12%**, date t=2.50, game t=1.47, BH q=0.424, train n=17 ROI +0.74%, folds 2/3 positive, exact inverse ROI -46.28%.
  - `NBA|1H|SPREAD|85-90|NO|opentotal_high`: OOS n=156 / 21 dates, hit 0.9038 (+3.29pp), ROI **+2.60%**, date t=1.97, game t=0.47, BH q=0.433, train ROI -1.59%, exact inverse ROI -38.30%.
- **Feature drift / degeneracy (important method note):**
  - R1 absolute sigma drifted lower after the train period (1H TOTAL OOS high-n=6 NO / 10 YES; 1Q TOTAL OOS high-n=0 both sides), so the high-sigma cells failed the predeclared n>=30 OOS filter; 8 of 12 possible cells passed. This is not a usable OOS condition.
  - R2 train spacing medians (2.0 NBA, 1.0 NHL) were below nearly all OOS legs, so the wide cell degenerates to the base 85-90 cell (e.g. NBA 1H TEAMTOTAL YES spacing_wide n=265 equals base n=265, ROI +2.32%) and narrow cells had <30 OOS legs; 7 of 16 possible cells passed.

## 4. Primary 85-90c reproduction and MA-01 benchmark (real asks, exact fee)
| variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | cons. BH q | exact-inverse ROI | inverse hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA|1H|SPREAD|85-90|NO | 375 | 24 | 0.872 | 0.8800 | +0.82 | -0.20% | +0.64 | 0.942 | -23.04% | 0.1200 |
| NBA|1H|TEAMTOTAL|85-90|NO | 264 | 24 | 0.871 | 0.8561 | -1.45 | -2.78% | +0.69 | 0.942 | -15.03% | 0.1439 |
| NBA|1H|TEAMTOTAL|85-90|YES | 265 | 24 | 0.871 | 0.9019 | +3.05 | +2.32% | -0.55 | 0.942 | -41.04% | 0.0981 |
| NBA|1H|TOTAL|85-90|NO | 185 | 24 | 0.870 | 0.8757 | +0.57 | -0.49% | +0.96 | 0.942 | -22.77% | 0.1243 |
| NBA|1H|TOTAL|85-90|YES | 193 | 24 | 0.871 | 0.8705 | -0.03 | -1.16% | -0.77 | 0.942 | -19.74% | 0.1295 |
| NBA|1Q|SPREAD|85-90|NO | 280 | 24 | 0.871 | 0.8643 | -0.66 | -1.88% | +0.29 | 0.942 | -13.46% | 0.1357 |
| NBA|1Q|TOTAL|85-90|NO | 145 | 24 | 0.871 | 0.8345 | -3.67 | -5.30% | +0.11 | 0.942 | +5.96% | 0.1655 |
| NBA|1Q|TOTAL|85-90|YES | 137 | 23 | 0.870 | 0.8905 | +2.06 | +1.20% | -0.69 | 0.942 | -31.73% | 0.1095 |
| NHL|1P|SPREAD|85-90|NO | 109 | 23 | 0.875 | 0.8716 | -0.37 | -1.54% | -1.30 | 0.942 | -16.52% | 0.1284 |
| NHL|1P|TOTAL|85-90|YES | 118 | 23 | 0.859 | 0.8051 | -5.35 | -7.31% | -1.16 | 0.942 | +13.30% | 0.1949 |

- **MA-01 reproduction** (`NBA|1H|TEAMTOTAL|85-90|YES`): OOS n=265, 24 dates, mean ask 0.8714, hit 0.9019 (+3.05pp), ROI **+2.32%**, date t=-0.55, game t=+1.35, train n=40 ROI +5.74%, folds 3/3 positive, exact inverse ROI -41.04% (inverse hit 0.0981). This reproduces prior runs; not certified.
- New SPREAD/NHL 85-90 cells are all negative or flat OOS: NBA 1H SPREAD NO -0.20% (t +0.64), NBA 1Q SPREAD NO -1.88% (t +0.29), NHL 1P SPREAD NO -1.54% (t -1.30), NHL 1P TOTAL YES -7.31% (t -1.16). No 85-90 cell is significant after BH.

## 5. Near-miss lines, exact inverse side and walk-forward selector
- **Boundary near-miss reproduction** (bands 80-85, 82-85, 90-92, 92-95 across all early markets/sides): 27 cells; mean OOS ROI **-1.15%** (9/27 positive); mean exact-inverse OOS ROI **-25.02%**.
Top near-miss cells:
| variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | exact-inverse ROI | inverse hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NHL|1P|TOTAL|80-85|YES|nearmiss_boundary | 58 | 20 | 0.833 | 0.9138 | +8.09 | +8.21% | +0.79 | -56.75% | 0.0862 |
| NBA|1H|TOTAL|90-92|YES|nearmiss_boundary | 90 | 21 | 0.905 | 0.9444 | +3.90 | +3.17% | -0.06 | -55.95% | 0.0556 |
| NBA|1H|TEAMTOTAL|92-95|YES|nearmiss_boundary | 99 | 20 | 0.928 | 0.9596 | +3.14 | +2.28% | +0.37 | -62.83% | 0.0404 |
| NBA|1Q|TOTAL|90-92|NO|nearmiss_boundary | 73 | 21 | 0.905 | 0.9315 | +2.68 | +1.84% | +2.38 | -45.36% | 0.0685 |
| NBA|1H|TEAMTOTAL|90-92|YES|nearmiss_boundary | 111 | 23 | 0.904 | 0.9279 | +2.37 | +1.50% | -0.53 | -44.48% | 0.0721 |
| NBA|1H|TOTAL|92-95|YES|nearmiss_boundary | 174 | 24 | 0.930 | 0.9540 | +2.38 | +1.47% | -0.56 | -55.51% | 0.0460 |

- New R5 boundary cells: `NBA|1Q|SPREAD|90-92|NO` +0.29% (n=133, t=1.39, BH q=0.829, inverse -33.89%); `NHL|1P|SPREAD|90-92|NO` -2.72% (n=73, inverse -10.71%); `NBA|1H|SPREAD|90-92|NO` -2.94% (n=188, inverse -8.50%). None certify.
- **Exact same-ticker inverse** (YES at ask p <-> NO at 1-bid on the same contract) is strongly negative in nearly every cell because it pays the spread plus a second taker fee plus fee drag; any high-vs-inverse gap is a price-band/vig effect, not a two-way mispricing.
- **Strict walk-forward train-only top-8 near-miss selector on the boundary grid:**
  - F1: n=295 (9 dates), OOS ROI -2.44% (t=+0.41), exact-inverse ROI -19.91%.
  - F2: n=387 (8 dates), OOS ROI +0.59% (t=+1.23), exact-inverse ROI -31.54%.
  - F3: n=383 (7 dates), OOS ROI -5.83% (t=-0.88), exact-inverse ROI +1.67%.
  Train-selected cells were negative/flat in 2 of 3 folds, confirming the hindsight-selection trap.

## 6. Calibration (OOS pooled early legs, exact ask/bid)
| side | band | n | mean price | hit | hit−price pp | ROI post-fee | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| YES | 70-75 | 429 | 0.719 | 0.7529 | +3.35 | +1.83% | 0.1876 |
| YES | 75-80 | 421 | 0.771 | 0.8029 | +3.17 | +1.48% | 0.1590 |
| YES | 80-85 | 541 | 0.823 | 0.8336 | +1.09 | -0.50% | 0.1386 |
| YES | 85-87 | 312 | 0.854 | 0.8590 | +0.47 | -0.61% | 0.1209 |
| YES | 87-90 | 401 | 0.880 | 0.8878 | +0.76 | -0.27% | 0.0995 |
| YES | 90-93 | 410 | 0.910 | 0.9220 | +1.20 | +0.21% | 0.0723 |
| YES | 93-95 | 257 | 0.935 | 0.9533 | +1.81 | +0.85% | 0.0450 |
| NO | 70-75 | 1104 | 0.720 | 0.6920 | -2.77 | -6.45% | 0.2130 |
| NO | 75-80 | 1063 | 0.769 | 0.7526 | -1.68 | -4.66% | 0.1863 |
| NO | 80-85 | 1109 | 0.821 | 0.8088 | -1.26 | -3.36% | 0.1551 |
| NO | 85-87 | 501 | 0.855 | 0.8523 | -0.30 | -1.50% | 0.1257 |
| NO | 87-90 | 857 | 0.881 | 0.8740 | -0.67 | -1.87% | 0.1100 |
| NO | 90-93 | 1389 | 0.915 | 0.9078 | -0.76 | -1.90% | 0.0836 |
| NO | 93-95 | 368 | 0.940 | 0.9321 | -0.79 | -1.89% | 0.0634 |

YES legs show small positive hit-minus-price gaps at 70-80c and 90-95c but turn negative after fees/spread in 80-87c; NO legs are negative across every band (fee/spread drag).

## 7. Leakage and validation checks
- [x] No protected DB opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal/-shm`).
- [x] ET slate dates derived from `tip_ts` UTC -> `America/New_York`; no raw UTC slicing. Loader-date match = 93.5%.
- [x] All rows satisfy `quote_ts < tip_ts` (True) and `0 < bid <= ask < 1` (True); spread <=5c applied.
- [x] Max date 2026-12-26; Nov 28-29 rows = 0; no future fitting data.
- [x] Full-game context uses opening consensus lines only; no closing lines enter selection.
- [x] All split thresholds and selector rankings fitted on train dates <=2026-11-30 only.
- [x] Real Kalshi asks/bids only; `synthetic_ask_used=False`; no `translated_main_fair`/zero-vig asks.
- [x] No maker-priced ROI/EDGE claim (taker fee only; maker adverse-selection simulator not claimed).
- [x] Every tested variant is listed in the ledger; primary BH over the 37 new formal variants and conservative BH over all 77 ledger rows both show 0 hits at q<=0.05.
- [x] No-overwrite guard checked: all target output paths absent/untracked in git before write; prior 1q/1h reports and ledgers were not modified.
- [x] Disk hygiene: no raw prediction CSV/parquet dumps were created; only compact JSON, ledger CSV, report MD, study/build scripts, and Agent37 logs remain; copied Agent37 input bundle removed after the run.

## 8. Compute
- Full scan ran on Agent37 Tier 2 (`agent37_runner.py run-batch`, 4 vCPU / 8 GB), batch `08b53e5107a04b72968b839e80b9e085`, job 60.593 s, runtime 91.709 s, estimated cost $0.000636; local Python only formatted this report. (Initial batch 088d1acb67d14a21b0d1e17521179413 failed on missing pyarrow; rerun with pyarrow succeeded.)
- Multiple-testing ledger: 77 rows = 37 formal new variants (R1-R5) + 10 base 85-90 reproduction cells + 27 boundary near-miss reproduction cells + 3 walk-forward selector folds.

## 9. Disposition and files
- **Disposition**: No variant promoted. Read-only research artifact. Keep MA-01 (`NBA 1H TEAMTOTAL YES 85-90c`) as WATCH forward-shadow only on ET dates after 2026-12-26 with pre-registered BH across the full grid; never quote full-sample ROI without OOS folds and the exact-inverse side. The family already has dreamer verdict NO EDGE / retired dead-end; this run adds no certified evidence to change that.
- `research/freebuff_runs/FBQ-FS-20261229-1846-0141_1q_1h_mispricing_report.md` (this report)
- `research/freebuff_runs/FBQ-FS-20261229-1846-0141_1q_1h_mispricing_results.json` (consolidated results)
- `research/freebuff_runs/FBQ-FS-20261229-1846-0141_1q_1h_mispricing_multiple_testing_ledger.csv` (all 77 variants)
- `research/freebuff_runs/fbq_fs_20261229_1846_0141_work/` (study script, report builder, Agent37 outputs/run log)
