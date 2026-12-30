# FBQ-FS-20261229-1749-0126 — 1Q/1H team total mispricing (NBA) at 85-90c vs full-game lines

**Verdict: NO DEPLOYABLE EDGE (WATCH only).** `EDGE=False`, `DEPLOYABLE_FIX=False`.
Research only. No orders, bets, trading APIs, live-model edits, DB writes, or git commits/pushes.
Primary 85-90c hypothesis is **not** supported after exact Kalshi taker fees and multiple-testing
control. The top new conditional cell (`NBA 1H TEAMTOTAL 85-90 YES | ladder_far_med`) is
small-train/fragile and is logged for forward-shadow only, not deployment.

## 1. Scope, data and the 1Q team-total data limitation
- **Data**: real Kalshi pre-tip top-of-book quotes from the frozen derived period panel
  `research/strategy_lab/leg_selection_grid_data/periods/snapshots.json` + settled outcomes
  and `floor_strike` from `mk_*.json` (read-only derived files; no DB opened).
- **Panel**: 79,340 raw ticker rows, 49 ET dates, 2026-11-06..2026-12-26. After bid-ask <= 5c filter: 61,484 rows. Target/control early legs built (both sides, exact same-ticker
  inverse): 28,478; with full-game opening-line context: 27,652 (97.1%).
- **1Q team-total limitation**: the frozen Kalshi period family set has `KXNBA1HTEAMTOTAL`
  (7,179 rows), but **no `KXNBA1QTEAMTOTAL` family** (rows=0). 1Q is
  therefore tested on **NBA 1Q TOTAL** (game total) as the early-period proxy, plus a derived
  1Q-total-vs-full-game parity context. This is a genuine data gap, not a silent substitution.
- **Full-game lines**: `research/freebuff_runs/matchup_rating_work/consensus_games.parquet`
  (NBA, 2026-11-06..2026-12-26). **Opening lines only** (`open_total`, `open_home_spread`) are used
  so no post-quote closing information enters the test. Join: 319/328 games (97.3%).
  Convention: positive `open_home_spread` = home underdog; home expected team points =
  (total - spread)/2, away = (total + spread)/2. Naive anchors: 0.5 x full-game team points
  for 1H TEAMTOTAL; 0.25 x full-game total for 1Q TOTAL.
- **Historical full-game-line models**: `hist_model_cache.json` from FBQ-FS-20261228-1841-0030,
  fitted on seasons <= 2025-26 only (1H team n=2,462 sigma=8.23; 1Q game n=3,579 sigma=8.08;
  1H game n=1,231 sigma=12.11). Used only for the market-vs-model split and calibration diagnostic.
- **Guardrails**: ET slate date from `tip_ts` UTC -> America/New_York (no UTC slicing); max date
  2026-12-26; Nov 28-29 excluded (rows=0); `quote_ts < tip_ts` true for 100% of rows;
  `0 < bid <= ask < 1` true for 100% of rows; spread <= 5c; real asks/bids only (no
  `translated_main_fair`/zero-vig synthetic asks); exact Kalshi taker fee
  `ceil(0.07*p*(1-p)*100)/100`; OOS ROI = sum(y - ask - fee)/sum(ask + fee). No maker-priced
  ROI/EDGE claim is made, so no maker adverse-selection simulation is claimed.
- **Walk-forward folds**: F1 train <=11-30 / test 12-01..12-10; F2 train <=12-10 /
  test 12-11..12-18; F3 train <=12-18 / test 12-19..12-26. All split thresholds are fitted on
  train dates <= 2026-11-30 only.
- **Compute**: full scan ran on Agent37 Tier 2 (`agent37_runner.py run-batch`, 4 GB), batch
  `0f6bc85314a2464cb7764987420f97b4`, job 65.9 s, estimated cost $0.000323; local Python only
  formatted this report.

## 2. Predeclared variants and multiple-testing ledger
All 90 ledger rows are in `FBQ-FS-20261229-1749-0126_1q_1h_team_total_mispricing_multiple_testing_ledger.csv`. The **primary BH family** is
the 28 new predeclared real-ask variants on NBA 1H TEAMTOTAL and 1Q TOTAL at 85-90c
(both sides, exact same-ticker inverse):
- **C1_strike_gap_open (8)**: per market/side train-median split of the side-consistent distance
  between the contract strike and the naive full-game anchor (`deep` vs `shallow` gap).
- **C2_market_vs_model (8)**: per market/side train-median split of real ask minus the pre-2026-27
  historical full-game-line model fair probability (`mkt_rich_vs_model` vs `mkt_cheap_vs_model`).
- **C3_home_away (4)**: NBA 1H TEAMTOTAL 85-90c split by opening-line home vs away team.
- **C4_ladder_distance (8)**: per market/side train-median split of the side-consistent distance
  of the strike from the same-game Kalshi ladder-implied median (`ladder_far_med` vs `ladder_near_med`).
- **Baseline/reproduction (not in primary BH, logged)**: 47 band cells (70-95c both sides, 1H TEAMTOTAL + 1Q TOTAL + 1H TOTAL control, coarse 85-90c including MA-01),
  12 boundary near-miss cells (82-85c / 90-92c both sides), and
  3 strict walk-forward selector folds.
- **BH**: primary BH over the 28 formal variants: **q<=0.05: 0**. Conservative BH over ALL 90 ledger rows with OOS p-values: **q<=0.05: 0**.
- **Certification gate**: BH q<=0.05, OOS ET-date-cluster t>=3, n>=50, dates>=10, OOS ROI>0,
  >=2/3 positive folds, positive train ROI. Gate-pass rows: **0**.
- **Train split thresholds** (<=2026-11-30): C1|1H|TEAMTOTAL|NO: thr=-9.688 (n=103); C1|1H|TEAMTOTAL|YES: thr=-8.062 (n=40); C2|1H|TEAMTOTAL|NO: thr=0.002 (n=103); C2|1H|TEAMTOTAL|YES: thr=0.036 (n=40); C4|1H|TEAMTOTAL|NO: thr=-8.571 (n=83); C4|1H|TEAMTOTAL|YES: thr=-8.195 (n=38); C1|1Q|TOTAL|NO: thr=-10.500 (n=126); C1|1Q|TOTAL|YES: thr=-7.750 (n=121); C2|1Q|TOTAL|NO: thr=-0.034 (n=126); C2|1Q|TOTAL|YES: thr=0.037 (n=121); C4|1Q|TOTAL|NO: thr=-9.282 (n=126); C4|1Q|TOTAL|YES: thr=-9.000 (n=121).

## 3. Out-of-sample results — primary 85-90c hypothesis (real asks, exact taker fee)
| variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | exact-inverse ROI | inverse hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA\|1H\|TEAMTOTAL\|85-90\|NO | 264 | 24 | 0.871 | 0.8561 | -1.45 | -2.78% | +0.69 | -15.03% | 0.1439 |
| NBA\|1H\|TEAMTOTAL\|85-90\|YES | 265 | 24 | 0.871 | 0.9019 | +3.05 | +2.32% | -0.55 | -41.04% | 0.0981 |
| NBA\|1H\|TOTAL\|85-90\|NO | 185 | 24 | 0.870 | 0.8757 | +0.57 | -0.49% | +0.96 | -22.77% | 0.1243 |
| NBA\|1H\|TOTAL\|85-90\|YES | 193 | 24 | 0.871 | 0.8705 | -0.03 | -1.16% | -0.77 | -19.74% | 0.1295 |
| NBA\|1Q\|TOTAL\|85-90\|NO | 145 | 24 | 0.871 | 0.8345 | -3.67 | -5.30% | +0.11 | +5.96% | 0.1655 |
| NBA\|1Q\|TOTAL\|85-90\|YES | 137 | 23 | 0.870 | 0.8905 | +2.06 | +1.20% | -0.69 | -31.73% | 0.1095 |

No 85-90c cell is significant: 1H TEAMTOTAL YES has a small positive hit gap (+3.05pp, ROI
+2.32%) but date t=-0.55; NO loses after fee/spread (-2.78%). 1Q TOTAL YES is +1.20% (t=-0.69) and
NO -5.30%. 1H TOTAL control is calibrated-to-negative (-1.16% YES, -0.49% NO).
The **exact same-ticker inverse side** of high-price legs is strongly negative in every cell
(-15% to -41% ROI): it pays the spread plus a second taker fee and ~6-10% fee capital drag on
low-price legs, so any high-vs-inverse gap is a price-band/vig effect, not a two-way mispricing.

### New predeclared variants — top OOS cells (full 28-row grid in ledger)
| family | variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | BH q | fold+ | train ROI | exact-inverse ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ladder_distance | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|ladder_far_med | 75 | 21 | 0.855 | 0.9467 | +9.16 | +9.43% | +2.37 | 0.393 | 1.00 | +3.41% | -72.11% |
| strike_gap_open | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|gap_shallow | 140 | 20 | 0.876 | 0.9286 | +5.21 | +4.75% | +1.11 | 0.771 | 1.00 | +8.32% | -55.52% |
| home_away | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|team_away | 130 | 24 | 0.871 | 0.9154 | +4.42 | +3.88% | +0.34 | 0.84 | 1.00 | +9.41% | -49.38% |
| ladder_distance | NBA\|1Q\|TOTAL\|85-90\|YES\|ladder_near_med | 39 | 17 | 0.886 | 0.9231 | +3.72 | +3.03% | +1.22 | 0.771 | 1.00 | -5.31% | -45.95% |
| market_vs_model | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|mkt_rich_vs_model | 100 | 20 | 0.868 | 0.9000 | +3.23 | +2.54% | +0.46 | 0.832 | 0.67 | +3.09% | -41.49% |
| market_vs_model | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|mkt_cheap_vs_model | 156 | 21 | 0.874 | 0.9038 | +3.00 | +2.26% | +0.54 | 0.832 | 1.00 | +8.39% | -41.25% |
| market_vs_model | NBA\|1Q\|TOTAL\|85-90\|YES\|mkt_rich_vs_model | 62 | 22 | 0.869 | 0.8871 | +1.77 | +0.88% | +0.71 | 0.771 | 0.33 | -1.41% | -29.44% |
| strike_gap_open | NBA\|1Q\|TOTAL\|85-90\|YES\|gap_deep | 60 | 22 | 0.866 | 0.8833 | +1.72 | +0.82% | +0.84 | 0.771 | 0.67 | -0.69% | -28.79% |
| home_away | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|team_home | 126 | 24 | 0.872 | 0.8889 | +1.71 | +0.81% | -0.79 | 0.84 | 0.67 | +1.74% | -32.98% |
| strike_gap_open | NBA\|1Q\|TOTAL\|85-90\|YES\|gap_shallow | 71 | 20 | 0.873 | 0.8873 | +1.44 | +0.49% | -0.96 | 0.855 | 0.67 | -8.26% | -28.57% |
| market_vs_model | NBA\|1Q\|TOTAL\|85-90\|YES\|mkt_cheap_vs_model | 69 | 20 | 0.870 | 0.8841 | +1.38 | +0.43% | -0.78 | 0.84 | 0.33 | -7.28% | -27.99% |
| strike_gap_open | NBA\|1Q\|TOTAL\|85-90\|NO\|gap_shallow | 36 | 18 | 0.879 | 0.8889 | +0.94 | -0.06% | -0.32 | 0.84 | 0.67 | +9.35% | -23.66% |

Across all 28 new formal cells: mean OOS ROI **-1.10%**, 11/28 positive; BH q<=0.05: **0/28**; certified gate-pass: **0**.
The top cell `NBA|1H|TEAMTOTAL|85-90|YES|ladder_far_med` has OOS n=75 / 21 dates, hit 94.67%,
ROI +9.43%, date t=+2.37 (p=0.014), BH q=0.393, train n=19 (small) and train ROI +3.41%,
inverse ROI -72.11%. It fails BH and train sample depth; WATCH forward-shadow only.
NO-side context cells are all negative or near zero after fees; `ladder_distance` and
`strike_gap_open` do not produce a stable two-sided edge.

## 4. Near-miss lines and exact inverse side
- **Near-miss base cells (target markets, bands 70-75 / 75-80 / 80-85 / 90-93 / 93-95 plus boundary
  82-85 / 90-92, both sides): 27 cells; mean OOS ROI -1.97% (8/27 positive);
  mean exact-inverse OOS ROI -20.25%.** Lower bands and 90-93/93-95 NO
  sides are generally negative; isolated positive YES cells (e.g. 1H TEAMTOTAL 85-87 YES +5.81%,
  93-95 YES +3.98%) are not BH-significant and their exact inverse is deeply negative.
| variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | inverse ROI | inverse hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA\|1H\|TEAMTOTAL\|70-75\|NO | 184 | 24 | 0.721 | 0.7337 | +1.32 | -0.92% | +0.25 | -18.71% | 0.2663 |
| NBA\|1H\|TEAMTOTAL\|70-75\|YES | 161 | 24 | 0.718 | 0.7453 | +2.70 | +0.95% | +0.48 | -22.26% | 0.2547 |
| NBA\|1H\|TEAMTOTAL\|75-80\|NO | 163 | 22 | 0.770 | 0.7546 | -1.54 | -4.48% | +0.95 | -11.07% | 0.2454 |
| NBA\|1H\|TEAMTOTAL\|75-80\|YES | 162 | 22 | 0.769 | 0.7963 | +2.73 | +0.92% | -0.35 | -25.79% | 0.2037 |
| NBA\|1H\|TEAMTOTAL\|80-85\|NO | 213 | 23 | 0.820 | 0.7793 | -4.04 | -6.77% | +0.06 | -3.47% | 0.2207 |
| NBA\|1H\|TEAMTOTAL\|80-85\|YES | 211 | 24 | 0.822 | 0.8199 | -0.23 | -2.11% | -0.71 | -19.59% | 0.1801 |
| NBA\|1H\|TEAMTOTAL\|82-85\|NO\|nearmiss_boundary | 117 | 20 | 0.831 | 0.7607 | -7.02 | -9.86% | -0.55 | +10.28% | 0.2393 |
| NBA\|1H\|TEAMTOTAL\|82-85\|YES\|nearmiss_boundary | 143 | 24 | 0.830 | 0.8112 | -1.93 | -3.85% | -0.38 | -12.65% | 0.1888 |
| NBA\|1H\|TEAMTOTAL\|90-92\|NO\|nearmiss_boundary | 94 | 23 | 0.904 | 0.9043 | -0.00 | -1.09% | +1.87 | -27.54% | 0.0957 |
| NBA\|1H\|TEAMTOTAL\|90-92\|YES\|nearmiss_boundary | 111 | 23 | 0.904 | 0.9279 | +2.37 | +1.50% | -0.53 | -44.48% | 0.0721 |
| NBA\|1H\|TEAMTOTAL\|90-93\|NO | 178 | 23 | 0.913 | 0.9157 | +0.26 | -0.80% | +0.88 | -33.01% | 0.0843 |
| NBA\|1H\|TEAMTOTAL\|90-93\|YES | 151 | 23 | 0.908 | 0.9338 | +2.54 | +1.67% | -0.74 | -47.48% | 0.0662 |
| NBA\|1H\|TEAMTOTAL\|93-95\|YES | 59 | 18 | 0.934 | 0.9661 | +3.24 | +2.37% | +0.65 | -67.37% | 0.0339 |
| NBA\|1Q\|TOTAL\|70-75\|NO | 90 | 23 | 0.720 | 0.7111 | -0.87 | -3.88% | +0.24 | -8.55% | 0.2889 |
| NBA\|1Q\|TOTAL\|70-75\|YES | 99 | 23 | 0.718 | 0.7374 | +1.91 | -0.12% | -0.38 | -17.20% | 0.2626 |
| NBA\|1Q\|TOTAL\|75-80\|NO | 110 | 23 | 0.769 | 0.7455 | -2.38 | -5.55% | -0.72 | -4.08% | 0.2545 |
| NBA\|1Q\|TOTAL\|75-80\|YES | 107 | 23 | 0.772 | 0.7944 | +2.20 | +0.25% | -1.06 | -21.93% | 0.2056 |
| NBA\|1Q\|TOTAL\|80-85\|NO | 131 | 24 | 0.822 | 0.8321 | +0.97 | -0.65% | +0.16 | -20.63% | 0.1679 |
| NBA\|1Q\|TOTAL\|80-85\|YES | 110 | 24 | 0.821 | 0.8091 | -1.23 | -3.31% | -2.08 | -11.50% | 0.1909 |
| NBA\|1Q\|TOTAL\|82-85\|NO\|nearmiss_boundary | 86 | 23 | 0.832 | 0.7907 | -4.09 | -6.34% | -1.27 | +4.35% | 0.2093 |
| NBA\|1Q\|TOTAL\|82-85\|YES\|nearmiss_boundary | 68 | 21 | 0.831 | 0.8529 | +2.15 | +1.05% | -1.33 | -28.47% | 0.1471 |
| NBA\|1Q\|TOTAL\|90-92\|NO\|nearmiss_boundary | 73 | 21 | 0.905 | 0.9315 | +2.68 | +1.84% | +2.38 | -45.36% | 0.0685 |
| NBA\|1Q\|TOTAL\|90-92\|YES\|nearmiss_boundary | 69 | 22 | 0.905 | 0.8841 | -2.09 | -3.37% | -0.89 | -7.19% | 0.1159 |
| NBA\|1Q\|TOTAL\|90-93\|NO | 158 | 24 | 0.916 | 0.9051 | -1.05 | -2.22% | +0.79 | -16.67% | 0.0949 |
| NBA\|1Q\|TOTAL\|90-93\|YES | 111 | 24 | 0.911 | 0.8829 | -2.77 | -4.10% | -1.30 | -1.66% | 0.1171 |
| NBA\|1Q\|TOTAL\|93-95\|NO | 42 | 22 | 0.940 | 0.9286 | -1.14 | -2.26% | +0.72 | -22.68% | 0.0714 |
| NBA\|1Q\|TOTAL\|93-95\|YES | 82 | 22 | 0.936 | 0.9268 | -0.94 | -2.05% | -0.97 | -22.08% | 0.0732 |

- **Strict walk-forward train-only top-8 boundary near-miss selector** (selects top boundary cells
  by train ROI, then evaluates on each next OOS fold):
| fold | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | exact-inverse ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| top8_boundary_F1 | 178 | 9 | 0.858 | 0.8483 | -0.99 | -2.49% | -0.68 | -18.13% |
| top8_boundary_F2 | 277 | 8 | 0.866 | 0.8628 | -0.27 | -1.61% | -1.25 | -18.79% |
| top8_boundary_F3 | 276 | 7 | 0.863 | 0.8297 | -3.35 | -5.18% | -2.30 | -2.63% |

The selector loses in all 3 OOS folds (-2.49%, -1.61%, -5.18%), confirming the hindsight-selection
trap in near-miss grids.

## 5. Calibration
OOS pooled calibration (both sides, real ask/bid, exact taker fee):
| period | mtype | side | band | n | mean price | hit | hit-price pp | ROI post-fee | Brier |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 1H | TEAMTOTAL | NO | 70-75 | 174 | 0.720 | 0.7299 | +0.97 | -1.40% | 0.1955 |
| 1H | TEAMTOTAL | YES | 70-75 | 155 | 0.719 | 0.7419 | +2.34 | +0.45% | 0.1920 |
| 1H | TEAMTOTAL | NO | 75-80 | 160 | 0.770 | 0.7562 | -1.40 | -4.30% | 0.1841 |
| 1H | TEAMTOTAL | YES | 75-80 | 156 | 0.769 | 0.8013 | +3.22 | +1.54% | 0.1597 |
| 1H | TEAMTOTAL | NO | 80-85 | 201 | 0.820 | 0.7761 | -4.43 | -7.21% | 0.1763 |
| 1H | TEAMTOTAL | YES | 80-85 | 202 | 0.822 | 0.8218 | -0.03 | -1.89% | 0.1465 |
| 1H | TEAMTOTAL | NO | 85-87 | 93 | 0.856 | 0.8495 | -0.62 | -1.88% | 0.1275 |
| 1H | TEAMTOTAL | YES | 85-87 | 94 | 0.855 | 0.9149 | +6.02 | +5.81% | 0.0816 |
| 1H | TEAMTOTAL | NO | 87-90 | 160 | 0.879 | 0.8562 | -2.29 | -3.70% | 0.1235 |
| 1H | TEAMTOTAL | YES | 87-90 | 162 | 0.881 | 0.8951 | +1.39 | +0.44% | 0.0943 |
| 1H | TEAMTOTAL | NO | 90-93 | 173 | 0.913 | 0.9191 | +0.58 | -0.45% | 0.0743 |
| 1H | TEAMTOTAL | YES | 90-93 | 144 | 0.908 | 0.9375 | +2.90 | +2.07% | 0.0593 |
| 1H | TEAMTOTAL | NO | 93-95 | 11 | 0.940 | 1.0000 | +6.00 | +5.26% | 0.0036 |
| 1H | TEAMTOTAL | YES | 93-95 | 54 | 0.934 | 0.9815 | +4.76 | +3.98% | 0.0203 |
| 1Q | TOTAL | NO | 70-75 | 85 | 0.720 | 0.7059 | -1.42 | -4.63% | 0.2075 |
| 1Q | TOTAL | YES | 70-75 | 96 | 0.718 | 0.7292 | +1.08 | -1.24% | 0.1974 |
| 1Q | TOTAL | NO | 75-80 | 106 | 0.769 | 0.7547 | -1.46 | -4.39% | 0.1853 |
| 1Q | TOTAL | YES | 75-80 | 101 | 0.772 | 0.7921 | +1.97 | -0.04% | 0.1647 |
| 1Q | TOTAL | NO | 80-85 | 124 | 0.822 | 0.8387 | +1.63 | +0.14% | 0.1358 |
| 1Q | TOTAL | YES | 80-85 | 106 | 0.821 | 0.8113 | -0.97 | -3.01% | 0.1519 |
| 1Q | TOTAL | NO | 85-87 | 54 | 0.855 | 0.8333 | -2.13 | -3.62% | 0.1389 |
| 1Q | TOTAL | YES | 85-87 | 51 | 0.855 | 0.8431 | -1.14 | -2.47% | 0.1326 |
| 1Q | TOTAL | NO | 87-90 | 86 | 0.882 | 0.8256 | -5.59 | -7.40% | 0.1476 |
| 1Q | TOTAL | YES | 87-90 | 80 | 0.880 | 0.9125 | +3.29 | +2.57% | 0.0808 |
| 1Q | TOTAL | NO | 90-93 | 151 | 0.916 | 0.9073 | -0.85 | -2.00% | 0.0850 |
| 1Q | TOTAL | YES | 90-93 | 106 | 0.911 | 0.8774 | -3.34 | -4.71% | 0.1090 |
| 1Q | TOTAL | NO | 93-95 | 41 | 0.940 | 0.9512 | +1.12 | +0.13% | 0.0465 |
| 1Q | TOTAL | YES | 93-95 | 78 | 0.936 | 0.9231 | -1.32 | -2.45% | 0.0713 |

Markets are broadly calibrated in hit rate across bands; post-fee ROI is negative in most NO
and near-miss cells. (1H TEAMTOTAL 93-95 NO has OOS n=11 < 30 so it is shown here but not
entered as a ledger variant cell.)

Train-fitted logistic calibration (train <=11-30, OOS folds; targets: 1H TEAMTOTAL + 1Q TOTAL):
| model | n_train | n_oos | OOS Brier | Brier vs market | extra coef z | extra coef p |
|---|---:|---:|---:|---:|---:|---:|
| price_only | 1691 | 3204 | 0.13486 | +0.00023 |  |  |
| price_plus_parity | 1619 | 3203 | 0.13498 | +0.00031 | +0.41 | 0.682 |
| price_plus_model | 1691 | 3204 | 0.13480 | +0.00018 | -1.28 | 0.2 |
| price_plus_ladder | 1619 | 3203 | 0.13581 | +0.00115 | -5.01 | 5.44e-07 |

Parity residual adds no reliable OOS calibration power (Brier delta +0.00012, z=+0.41, p=0.68);
market-vs-model residual is also weak (Brier improves only 0.00006, z=-1.28, p=0.20). The
ladder-distance term has an in-sample z=-5.01 but **worsens** OOS Brier vs price-only (+0.00095),
so it is not reliable. Price-only OOS Brier is 0.13486 vs market 0.13463 (delta +0.00023).

## 6. Leakage and validation checks
- [x] No protected DB opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal/-shm`).
- [x] ET slate dates derived from `tip_ts` UTC -> America/New_York; match with loader close-time ET date = 93.5%; no raw UTC slicing.
- [x] All rows satisfy `quote_ts < tip_ts` (True) and `0 < bid <= ask < 1` (True); spread <= 5c filter applied.
- [x] Max date 2026-12-26; Nov 28-29 excluded (raw rows 0, after 0); no future fitting data.
- [x] Full-game context uses opening consensus lines only; no closing-line information enters selection.
- [x] Historical model fits use seasons <= 2025-26 only (max date 2026-04-12).
- [x] All split thresholds and selector rankings fitted on train dates <= 2026-11-30 only.
- [x] Real Kalshi asks/bids only; `synthetic_ask_used=False`; no `translated_main_fair`/zero-vig asks.
- [x] No maker-priced ROI/EDGE claim (taker fee only; maker adversary simulator not claimed).
- [x] Every tested variant is listed in the ledger; BH primary over new formal C1-C4 and conservative
      sensitivity BH over all ledger rows both show 0 hits at q<=0.05.
- [x] No-overwrite guard checked: all target output paths absent/untracked in git before write; prior
      1Q/1H reports and ledgers were not modified.
- [x] Disk hygiene: no raw prediction CSV/parquet dumps were created; only compact JSON, ledger CSV,
      report MD, and the study script remain; copied Agent37 inputs were removed after the run.

## 7. Disposition and files
- **Disposition**: No variant promoted. Read-only research artifact. Keep MA-01
  (`NBA 1H TEAMTOTAL YES 85-90c`) and the fragile `NBA 1H TEAMTOTAL 85-90 YES | ladder_far_med`
  cell as WATCH forward-shadow only on ET dates after 2026-12-26 with pre-registered BH across the
  full grid; never quote full-sample ROI without OOS folds and the exact-inverse side.
- `research/freebuff_runs/FBQ-FS-20261229-1749-0126_1q_1h_team_total_mispricing_report.md` (this report)
- `research/freebuff_runs/FBQ-FS-20261229-1749-0126_1q_1h_team_total_mispricing_results.json` (consolidated results)
- `research/freebuff_runs/FBQ-FS-20261229-1749-0126_1q_1h_team_total_mispricing_multiple_testing_ledger.csv` (all 90 variants)
- `research/freebuff_runs/fbq_fs_20261229_1749_0126_work/` (study script, Agent37 outputs/run log, report builder)
