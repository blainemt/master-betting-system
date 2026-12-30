# FBQ-FS-20261229-0502-0054 — 1Q/1H team-total mispricing (NBA) at 85-90c vs full-game lines

**Verdict: NO DEPLOYABLE EDGE.** `EDGE=False`, `DEPLOYABLE_FIX=False`.
Research only. No orders, bets, trading APIs, live-model edits, DB writes, or git commits.
Primary 85-90c hypothesis is **not** supported. One **fragile** near-miss conditional
(`NBA 1H TEAMTOTAL 90-93 YES | parity_high`) passes the predeclared gate
(n=51 OOS legs, only 8 train legs) and is listed for forward-shadow only, not deployment.

## 1. Scope, data and the 1Q team-total data limitation
- **Data**: real Kalshi pre-tip top-of-book quotes from
  `research/strategy_lab/leg_selection_grid_data/periods/snapshots.json` + settled
  outcomes/`floor_strike` from `mk_*.json` (read-only derived files; no DB opened).
- **Panel**: 79,340 raw ticker rows, 49 ET dates, 2026-11-06..2026-12-26. After
  bid-ask <= 5c filter: 61,484 rows. NBA target legs (1H TEAMTOTAL + 1Q TOTAL, both
  sides): 29,267 leg rows; 5,051 legs in the 70-95c band grid.
- **1Q team-total limitation**: the frozen Kalshi period family set has
  `KXNBA1HTEAMTOTAL` (7,179 rows), but **no `KXNBA1QTEAMTOTAL` family**. 1Q is
  therefore tested on **1Q TOTAL** (game total) as the 1Q early-period proxy, plus a
  derived 1Q-total-vs-full-game-line parity residual. This is a genuine data gap,
  not a silent substitution.
- **Full-game lines**: `consensus_games.parquet` (NBA, 2026-11-06..2026-12-26).
  **Opening lines only** (`open_total`, `open_home_spread`) are used for context so
  no post-quote closing information enters the test. Join: 319/328 games (97.3%).
  Convention: positive `open_home_spread` = home underdog; home expected team points
  = (total - spread)/2, away = (total + spread)/2.
- **Guardrails**: ET slate date via `close_time` UTC -> America/New_York (loader);
  max date 2026-12-26; 2026-11-28/29 excluded; `quote_ts < tip_ts` true for 100% of
  rows; `0 < bid <= ask < 1` true for 100% of rows; spread <= 5c; real asks/bids only
  (no `translated_main_fair`/zero-vig synthetic asks); exact Kalshi taker fee
  `ceil(0.07*p*(1-p)*100)/100`; no maker-priced ROI/EDGE claim (no maker sim
  required); all thresholds fitted on train dates <= 2026-11-30 only.
- **Walk-forward folds**: F1 train <=11-30 / test 12-01..12-10; F2 train <=12-10 /
  test 12-11..12-18; F3 train <=12-18 / test 12-19..12-26.
- **Compute**: heavy scan ran on Agent37 Tier 2 (`agent37_runner.py run-batch`,
  4 GB), script in `research/freebuff_runs/fbq_fs_20261229_0502_0054_work/`.

## 2. Predeclared variants and multiple-testing ledger
All 55 formal variants are in
`FBQ-FS-20261229-0502-0054_1q_1h_team_total_mispricing_multiple_testing_ledger.csv`
(and `_results.json` `ledger_rows`):
- **A_band_cell (31)**: NBA 1H TEAMTOTAL and 1Q TOTAL band cells 70-75, 75-80, 80-85,
  85-87, 87-90, 90-93, 93-95 and coarse 85-90, both YES and NO; exact same-ticker
  inverse computed for every row.
- **B_fg_parity (24)**: NEW full-game parity conditional. Per-game implied period
  median from the real quote ladder minus the full-game opening-line expected share
  (1H team: median 1H team-total strike - 0.5 * full-game open team total; 1Q total:
  median 1Q-total strike - 0.25 * full-game open total). Train-median split
  (1H|TEAMTOTAL thr=1.223; 1Q|TOTAL thr=1.493), for 80-85 / 85-90 / 90-93 bands,
  both sides. Distinct from prior run 2322-0045 N5 (which split on raw open-line
  level/size/team role, not market-implied vs full-game parity).
- **BH**: OOS date-cluster p-values over all 55 formal variants. BH q<=0.05: **2 of 55**.
- **Certification gate**: BH q<=0.05, OOS date-t>=3, n>=50, dates>=10, OOS ROI>0,
  >=2/3 positive folds, positive train ROI. Gate-pass rows: **1**.

## 3. Out-of-sample results — primary 85-90c hypothesis (real asks, exact fee)
| variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | BH q | exact-inverse ROI | inverse hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA 1H TEAMTOTAL 85-90 YES (MA-01 repro) | 265 | 24 | 0.871 | 0.9019 | +3.05 | +2.35% | +0.27 | 0.911 | -35.60% | 0.098 |
| NBA 1H TEAMTOTAL 85-90 NO | 264 | 25 | 0.871 | 0.8561 | -1.45 | -2.75% | +1.21 | 0.911 | -12.07% | 0.144 |
| NBA 1Q TOTAL 85-90 YES (1Q proxy) | 137 | 23 | 0.870 | 0.8905 | +2.06 | +1.16% | -0.69 | 0.911 | -30.58% | 0.109 |
| NBA 1Q TOTAL 85-90 NO (1Q proxy) | 145 | 24 | 0.871 | 0.8345 | -3.67 | -5.20% | +0.12 | 0.911 | +7.62% | 0.166 |

No 85-90c cell is significant after BH. The positive YES gaps are within noise
(date t near 0); NO sides lose after fee/spread. The exact inverse side of YES at
85-90 is strongly **negative** (fee/spread drag), not a separate edge.

## 4. Near-miss lines and exact inverse side
Selected near-miss cells (80-85 / 90-93 / 93-95 and lower 70-85 bands; full grid in ledger):
| variant | n_oos | dates | mean ask | hit | gap pp | OOS ROI | date t | BH q | inv ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA 1H TEAMTOTAL 90-93 YES | 151 | 23 | 0.908 | 0.9338 | +2.54 | +1.64% | -0.72 | 0.911 | -44.76% |
| NBA 1H TEAMTOTAL 93-95 YES | 59 | 17 | 0.934 | 0.9661 | +3.24 | +2.33% | +2.68 | 0.114 | -59.36% |
| NBA 1H TEAMTOTAL 85-87 YES | 97 | 23 | 0.855 | 0.9175 | +6.30 | +6.07% | +2.65 | 0.114 | -49.68% |
| NBA 1H TEAMTOTAL 80-85 YES | 211 | 25 | 0.822 | 0.8199 | -0.23 | -2.04% | -0.69 | 0.911 | -17.93% |
| NBA 1H TEAMTOTAL 80-85 NO | 213 | 24 | 0.820 | 0.7793 | -4.04 | -6.59% | +0.06 | 0.911 | -2.12% |
| NBA 1H TEAMTOTAL 75-80 YES | 162 | 23 | 0.769 | 0.7963 | +2.73 | +0.87% | -0.24 | 0.911 | -23.65% |
| NBA 1H TEAMTOTAL 70-75 YES | 161 | 24 | 0.718 | 0.7453 | +2.70 | +0.93% | +1.23 | 0.911 | -21.02% |
| NBA 1Q TOTAL 90-93 YES | 111 | 24 | 0.911 | 0.8829 | -2.77 | -4.04% | -1.29 | 0.930 | -3.25% |
| NBA 1Q TOTAL 80-85 YES | 110 | 24 | 0.821 | 0.8091 | -1.23 | -3.33% | -2.08 | 0.975 | -10.79% |
| NBA 1Q TOTAL 75-80 NO | 110 | 23 | 0.769 | 0.7455 | -2.38 | -5.41% | -0.73 | 0.911 | -3.63% |

Near-miss bands are mixed and mostly negative; no near-miss band cell certifies.
The exact inverse leg is negative in nearly every cell because buying the other
side at `1 - bid` pays the spread plus a second taker fee.

## 5. Full-game parity conditional results (B_fg_parity)
Key rows (all 24 in ledger; `parity_high` = period-implied median above train median
of implied-minus-full-game-open expected share):
| variant | n_oos | dates | hit | ask | OOS ROI | date t | BH q | train_n | train ROI | inv ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **NBA 1H TEAMTOTAL 90-93 YES parity_high** | 51 | 17 | 0.9608 | 0.907 | **+4.71%** | **+4.07** | **0.0122** | **8** | +9.19% | -61.73% |
| NBA 1H TEAMTOTAL 90-93 YES parity_low | 93 | 21 | 0.9247 | 0.909 | +0.58% | -0.91 | 0.911 | 6 | +9.00% | -38.96% |
| NBA 1H TEAMTOTAL 85-90 YES parity_high | 86 | 21 | 0.8837 | 0.870 | +0.52% | -0.30 | 0.911 | n/a | n/a | -27.12% |
| NBA 1H TEAMTOTAL 85-90 YES parity_low | 170 | 21 | 0.9118 | 0.872 | +3.34% | -0.11 | 0.911 | n/a | n/a | -40.76% |
| NBA 1H TEAMTOTAL 80-85 YES parity_high | 59 | 19 | 0.7627 | 0.822 | -8.78% | -0.83 | 0.911 | 19 | -0.18% | +2.84% |
| NBA 1Q TOTAL 85-90 YES parity_high | 45 | 20 | 0.9556 | 0.870 | +8.46% | +7.16 | 2.3e-05 | 61 | -3.15% | -68.94% |
| NBA 1Q TOTAL 85-90 YES parity_low | 86 | 23 | 0.8488 | 0.870 | -3.51% | -1.57 | 0.951 | 60 | -5.34% | -6.17% |
| NBA 1Q TOTAL 90-93 YES parity_high | 33 | 20 | 0.8788 | 0.909 | -4.35% | -0.62 | 0.911 | 37 | -8.64% | +1.25% |

The single gate-pass is **fragile**: 51 OOS legs / 42 games / 17 dates, only 8 train
legs (8/8 hits), game-level t=1.79 vs date-level t=4.07, and the same parity split is
not consistent in the adjacent 85-90 band (high +0.52% vs low +3.34%) or in 80-85
(high -8.78%). The 1Q parity-high 85-90 row has striking OOS ROI but fails the gate
(n=45<50, negative train ROI -3.15%) and is **not** certified. Treat the one gate-pass
as a forward-shadow candidate only, not a deployable edge.

## 6. Calibration (OOS pooled, real ask, exact fee)
| period | mtype | side | band | n | mean price | hit | hit-price pp | ROI | Brier |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1H | TEAMTOTAL | NO | 70-75 | 184 | 0.721 | 0.7337 | +1.32 | -1.05% | 0.1937 |
| 1H | TEAMTOTAL | YES | 70-75 | 161 | 0.718 | 0.7453 | +2.70 | +0.93% | 0.1904 |
| 1H | TEAMTOTAL | NO | 75-80 | 163 | 0.770 | 0.7546 | -1.54 | -4.38% | 0.1851 |
| 1H | TEAMTOTAL | YES | 75-80 | 162 | 0.769 | 0.7963 | +2.73 | +0.87% | 0.1623 |
| 1H | TEAMTOTAL | NO | 80-85 | 213 | 0.820 | 0.7793 | -4.04 | -6.59% | 0.1745 |
| 1H | TEAMTOTAL | YES | 80-85 | 211 | 0.822 | 0.8199 | -0.23 | -2.04% | 0.1479 |
| 1H | TEAMTOTAL | NO | 85-87 | 99 | 0.856 | 0.8485 | -0.74 | -2.02% | 0.1281 |
| 1H | TEAMTOTAL | YES | 85-87 | 97 | 0.855 | 0.9175 | +6.30 | +6.07% | 0.0797 |
| 1H | TEAMTOTAL | NO | 87-90 | 165 | 0.879 | 0.8606 | -1.87 | -3.20% | 0.1202 |
| 1H | TEAMTOTAL | YES | 87-90 | 168 | 0.881 | 0.8929 | +1.17 | +0.21% | 0.0961 |
| 1H | TEAMTOTAL | NO | 90-93 | 178 | 0.913 | 0.9157 | +0.26 | -0.80% | 0.0770 |
| 1H | TEAMTOTAL | YES | 90-93 | 151 | 0.908 | 0.9338 | +2.54 | +1.64% | 0.0622 |
| 1H | TEAMTOTAL | NO | 93-95 | 11 | 0.940 | 1.0000 | +6.00 | +5.21% | 0.0036 |
| 1H | TEAMTOTAL | YES | 93-95 | 59 | 0.934 | 0.9661 | +3.24 | +2.33% | 0.0336 |
| 1Q | TOTAL | NO | 70-75 | 90 | 0.720 | 0.7111 | -0.87 | -3.80% | 0.2050 |
| 1Q | TOTAL | YES | 70-75 | 99 | 0.718 | 0.7374 | +1.91 | -0.11% | 0.1939 |
| 1Q | TOTAL | NO | 75-80 | 110 | 0.769 | 0.7455 | -2.38 | -5.41% | 0.1902 |
| 1Q | TOTAL | YES | 75-80 | 107 | 0.772 | 0.7944 | +2.20 | +0.20% | 0.1630 |
| 1Q | TOTAL | NO | 80-85 | 131 | 0.822 | 0.8321 | +0.97 | -0.59% | 0.1405 |
| 1Q | TOTAL | YES | 80-85 | 110 | 0.821 | 0.8091 | -1.23 | -3.33% | 0.1532 |
| 1Q | TOTAL | NO | 85-87 | 55 | 0.855 | 0.8364 | -1.82 | -3.25% | 0.1368 |
| 1Q | TOTAL | YES | 85-87 | 54 | 0.855 | 0.8519 | -0.28 | -1.45% | 0.1263 |
| 1Q | TOTAL | NO | 87-90 | 90 | 0.881 | 0.8333 | -4.80 | -6.40% | 0.1417 |
| 1Q | TOTAL | YES | 87-90 | 83 | 0.880 | 0.9157 | +3.58 | +2.86% | 0.0784 |
| 1Q | TOTAL | NO | 90-93 | 158 | 0.916 | 0.9051 | -1.05 | -2.15% | 0.0866 |
| 1Q | TOTAL | YES | 90-93 | 111 | 0.911 | 0.8829 | -2.77 | -4.04% | 0.1045 |
| 1Q | TOTAL | NO | 93-95 | 42 | 0.940 | 0.9286 | -1.14 | -2.23% | 0.0665 |
| 1Q | TOTAL | YES | 93-95 | 82 | 0.936 | 0.9268 | -0.94 | -2.02% | 0.0680 |

Markets are broadly calibrated; NO-side ROI is negative across bands from fee/spread.
Train-fitted logistic calibration (pooled 1H TEAMTOTAL + 1Q TOTAL, both sides, 70-95c,
train n=1,619, OOS n=3,203): price-only OOS Brier 0.13503; price+parity Brier 0.13498
(delta -0.00006), parity coefficient z=0.41, p=0.68 -> the parity residual adds no
reliable OOS predictive power in the pooled model, consistent with the fragility note.

## 7. Leakage and validation checks
- [x] No protected DB opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal/-shm`).
- [x] ET slate dates derived from UTC timestamps via America/New_York (loader), not string slicing.
- [x] All rows satisfy `quote_ts < tip_ts`; all rows satisfy `0 < bid <= ask < 1`.
- [x] Max date 2026-12-26; Nov 28-29 excluded; no future fitting data.
- [x] Opening full-game lines only for parity/splits; no closing-line context.
- [x] Parity split thresholds and logistic coefficients fitted on train dates only (<=2026-11-30).
- [x] Real Kalshi ask/bid only; no synthetic fair/zero-vig asks; no maker fill/ROI claim.
- [x] Every tested variant (55) is in the multiple-testing ledger; BH applied over all formal variants.
- [x] Prior study report/JSON/ledger (2322-0045) not modified; all new files use versioned names.

## 8. Decision
- **Primary question (NBA 1H TEAMTOTAL / 1Q TOTAL at 85-90c)**: no systematic mispricing found;
  edge is not statistically or economically certified after fee and multiple testing.
- **1Q team totals specifically**: cannot be tested directly because Kalshi has no
  `KXNBA1QTEAMTOTAL` market in the frozen panel; 1Q TOTAL is only a proxy.
- **Near-miss / inverse**: no near-miss band certifies; exact inverse side is negative.
- **Forward-shadow candidate only**: `NBA 1H TEAMTOTAL 90-93 YES | parity_high`
  (fragile, n=51 OOS, 8 train legs). Do not deploy or size this without forward shadow
  evidence; re-check on new dates after 2026-12-26.

Files:
- `research/freebuff_runs/FBQ-FS-20261229-0502-0054_1q_1h_team_total_mispricing_report.md`
- `research/freebuff_runs/FBQ-FS-20261229-0502-0054_1q_1h_team_total_mispricing_results.json`
- `research/freebuff_runs/FBQ-FS-20261229-0502-0054_1q_1h_team_total_mispricing_multiple_testing_ledger.csv`
- `research/freebuff_runs/fbq_fs_20261229_0502_0054_work/fbq_fs_20261229_0502_0054_study.py`
