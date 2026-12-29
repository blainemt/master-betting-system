# FBQ-452: Empirical Same-Night Cross-Sport & Multi-Game Factor Correlation Matrix (Ledoit-Wolf Shrinkage) to Prevent Slate-Wide Drawdowns

- **Study:** FBQ-452 (SLQ-047 Child #2) — generated 2026-12-24
- **Verdict:** **NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`)
- **Confidence:** multiplicity=**high**, F3 coverage=**high**, correlation structure=**high**, positive-EV sleeve transfer=**high**

## Strongest counterargument (confirmed)
Cross-game/cross-sport residual correlations across independent games are near zero in full ET-aligned F3 (sum offdiag r^2=0.00006, permutation p=0.9995) and unstable across historical seasons (train NBA-NHL r=+0.12, OOS -0.05), so LW shrinkage collapses to the identity and covariance budgeting is pure noise.

## Data, split, and guardrails
- Fee: `ceil(0.07*p*(1-p)*100)/100`; liquidity `spread<=0.05`; DNP excluded; Nov 28-29 excluded from all folds.
- CoS-064 #1: strictly no `translated_main_fair` (fair==ask) rows in ROI/EDGE claims; real-vig `consensus_main`/`book_contract`/`book_game_contract` and real Kalshi asks only. Taker-only; no maker ROI claims.
- CoS-064 #2: F3 ET slate_date = `CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMP)) AS DATE)`; full quote_time_log + results.jsonl Dec-2026 coverage = **21 ET dates, 57,450 unique legs, 57,450 rows** (2026-12-03..2026-12-24); 15+ dates / 23k+ legs gate=True. No UTC[:10] slicing.
  - NBA: 26,817 rows, 17 ET dates, 104 games (2026-12-03..2026-12-24)
  - NCAAB: 26,391 rows, 20 ET dates, 729 games (2026-12-03..2026-12-23)
  - NHL: 4,242 rows, 17 ET dates, 99 games (2026-12-03..2026-12-22)
- Parent forward-legs Dec-2026 diagnostic: 24,064 rows / 16 PT-dated days, fee-adjusted ROI=-0.030902; ET date labels differ from PT occurrence dates, confirming the ET join requirement.

## Empirical same-night factor correlation matrix (train-only fit)
| Fold | train_seasons | n_dates | sports | LW shrinkage | sample sum r^2 | perm p (B=2000) | PC1 share | perm p PC1 | rho_game | rho_samesport_diffgame | rho_cross_sport |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 2023-24 | 190 | NBA,NHL,NFL | 0.248416 | 0.040224 | 0.29035 | 0.382281 | 0.25537 | -0.013964 | 0.0 | 0.0 |
| F2 | 2023-24,2024-25 | 388 | NBA,NHL,NFL,NCAAB | 0.146447 | 0.047858 | 0.16192 | 0.281771 | 0.33283 | -0.018545 | 0.0 | -0.0 |
| F3 | 2023-24,2024-25,2025-26 | 584 | NBA,NHL,NFL,NCAAB | 0.111255 | 0.01817 | 0.51074 | 0.274741 | 0.37531 | -0.019487 | 0.0 | -0.0 |

### OOS factor stability diagnostic (not fitted)
| Fold | test_window | n_dates | sports | sample sum r^2 | perm p (B=2000) | PC1 share | rho_game | rho_cross_sport |
|---|---|---:|---|---:|---:|---:|---:|---:|
| F1 | 2024-25 | 190 | NBA,NHL,NFL | 0.03735 | 0.33033 | 0.364679 | -0.022624 | -0.0 |
| F2 | 2025-26 | 196 | NBA,NHL,NFL,NCAAB | 0.0526 | 0.52374 | 0.281787 | -0.021129 | -0.0 |
| F3 | 2026-12-ET | 21 | NBA,NHL,NCAAB | 5.9e-05 | 1.0 | 0.335377 | -0.006951 | 0.0 |

### Train Ledoit-Wolf shrunk correlation matrices

**F1 train** (sports ['NBA', 'NHL', 'NFL'], shrinkage=0.248416):
```
NBA    +1.0000 +0.1073 -0.0191
NHL    +0.1073 +1.0000 -0.0187
NFL    -0.0191 -0.0187 +1.0000
```

**F2 train** (sports ['NBA', 'NHL', 'NFL', 'NCAAB'], shrinkage=0.146447):
```
NBA    +1.0000 +0.1089 +0.0215 +0.0182
NHL    +0.1089 +1.0000 -0.0362 -0.0220
NFL    +0.0215 -0.0362 +1.0000 +0.0545
NCAAB  +0.0182 -0.0220 +0.0545 +1.0000
```

**F3 train** (sports ['NBA', 'NHL', 'NFL', 'NCAAB'], shrinkage=0.111255):
```
NBA    +1.0000 +0.0583 -0.0003 -0.0111
NHL    +0.0583 +1.0000 -0.0318 -0.0240
NFL    -0.0003 -0.0318 +1.0000 +0.0429
NCAAB  -0.0111 -0.0240 +0.0429 +1.0000
```

**F3 OOS sample date-level residual correlation** (ET dates=21, sports ['NBA', 'NHL', 'NCAAB'], LW shrinkage=1.0):
```
NBA    +1.0000 +0.0021 +0.0043
NHL    +0.0021 +1.0000 +0.0027
NCAAB  +0.0043 +0.0027 +1.0000
```
F3 OOS Ledoit-Wolf shrunk correlation is the identity matrix (all off-diagonals 0.0000).

## Strict train-only EV gate (real-vig, fee-adjusted, date-clustered B=2000)
| Fold | sleeve | train n | dates | train ROI | CI95 date | pass |
|---|---|---:|---:|---:|---|---|
| F1 | raw_realvig_NBA | 23692 | 152 | -0.098069 | [-0.098194, -0.097937] | False |
| F1 | raw_realvig_NHL | 1102 | 102 | -0.09563 | [-0.096259, -0.094994] | False |
| F1 | raw_realvig_NFL | 16886 | 46 | -0.095461 | [-0.095814, -0.095189] | False |
| F1 | raw_realvig_NCAAB | 0 | 0 | None | [None, None] | False |
| F1 | stream_S1_NFL | 0 | 0 | None | [None, None] | False |
| F1 | stream_S3_NBA | 0 | 0 | None | [None, None] | False |
| F1 | stream_S4_NHL | 0 | 0 | None | [None, None] | False |
| F2 | raw_realvig_NBA | 47464 | 313 | -0.097807 | [-0.097899, -0.097712] | False |
| F2 | raw_realvig_NHL | 1930 | 197 | -0.095646 | [-0.096027, -0.095303] | False |
| F2 | raw_realvig_NFL | 35676 | 95 | -0.09571 | [-0.095913, -0.095539] | False |
| F2 | raw_realvig_NCAAB | 33900 | 149 | -0.082618 | [-0.082744, -0.0825] | False |
| F2 | stream_S1_NFL | 751 | 47 | 0.094394 | [0.016223, 0.179067] | True |
| F2 | stream_S3_NBA | 18107 | 160 | 0.220611 | [0.172196, 0.266969] | True |
| F2 | stream_S4_NHL | 190 | 95 | None | [None, None] | False |
| F3 | raw_realvig_NBA | 70170 | 472 | -0.097663 | [-0.097731, -0.097593] | False |
| F3 | raw_realvig_NHL | 2748 | 288 | -0.095823 | [-0.096098, -0.095567] | False |
| F3 | raw_realvig_NCAAB | 67332 | 294 | -0.082268 | [-0.082367, -0.082174] | False |

- F1 (train 2023-24) and F3 (all historical train) reject every raw real-vig sleeve -> zero qualifying bets under the strict gate.
- F2 (train 2023-24..2024-25) passes only the pre-selected FBQ-378 streams S1 (NFL) and S3 (NBA); S4 (NHL, n=190) fails the date-clustered LCB>0 gate. Stream-selection caveat: S1/S3 were selected on 2024-25 data by the parent study, so F2 positive-EV availability is not fully independent of the test-generation process.

### F3 gate-relaxed diagnostic (not a positive-EV / EDGE claim)
| Sport | n real Kalshi ask legs | date-cluster fee-adjusted ROI (95% CI) | game-cluster fee-adjusted ROI (95% CI) |
|---|---:|---|---|
| NBA | 26,817 | -0.046624 [-0.047679, -0.045454] | -0.046624 [-0.047345, -0.045929] |
| NCAAB | 26,391 | -0.045744 [-0.048163, -0.044157] | -0.045744 [-0.046534, -0.045005] |
| NHL | 4,242 | -0.045832 [-0.047187, -0.044327] | -0.045832 [-0.047092, -0.044725] |

## OOS fee-adjusted sleeve ROI (qualified sleeves only)
| Fold | sport | n_games | date-cluster ROI (95% CI) | game-cluster ROI (95% CI) |
|---|---|---:|---|---|
| F2 | NBA | 427 | 0.249529 [0.203287, 0.295999] | 0.249529 [0.199698, 0.298462] |
| F2 | NFL | 153 | 0.160493 [0.062376, 0.24819] | 0.160493 [0.059253, 0.255809] |

## Portfolio comparison: equal-cap vs Ledoit-Wolf correlation-budgeted fractional Kelly
Exposure k=0.3, per-leg weight cap=0.06, per-date cap=$250, exact $1 integer contracts; B=2000 paired circular 5-date block bootstrap; BH q + Holm p across 9 tests.
| Fold | B0 | n_dates | equal_cap med_log10W | LW med_log10W | delta_log10W (CI95) | matched | equal_cap CVaR95 | LW CVaR95 | CVaR reduction % (CI95) | p(>=15%) / p(>=20%) | q_bh logW / CVaR15 / CVaR20 | holm logW / CVaR15 / CVaR20 |
|---|---:|---:|---:|---:|---|---:|---:|---|---|---:|---|
| F2 | 250 | 177 | 1.691256 | 1.585908 | -0.110686 [-0.28109, 0.05261] | True | 0.063157 | 0.082467 | -36.728 [-119.975, 25.827] | 0.9335 / 0.9555 | 0.582 / 0.999 / 0.999 | 1.0 / 1.0 / 1.0 |
| F2 | 1000 | 177 | 1.135688 | 1.027174 | -0.110181 [-0.273067, 0.039278] | True | 0.046029 | 0.064723 | -44.3 [-121.238, 20.238] | 0.9625 / 0.974 | 0.582 / 0.999 / 0.999 | 1.0 / 1.0 / 1.0 |
| F2 | 5000 | 177 | 0.532558 | 0.403717 | -0.128079 [-0.270106, 0.007022] | True | 0.024721 | 0.032621 | -34.221 [-89.688, 8.822] | 0.9935 / 0.999 | 0.582 / 0.999 / 0.999 | 0.594 / 1.0 / 1.0 |

- F1/F3 have no qualifying positive-EV sleeves after the strict train-only gate, so no portfolio comparison is run there (zero bets); the correlation-budgeting test is powered only by F2.

## Interpretation & verdict
- Same-night cross-sport residual correlation at the leg level is ~0.000 in every season (hierarchical pair-moment estimator), while date×sport aggregate correlation in train is driven by sampling noise (NBA-NHL +0.12 in F2 train, -0.05 in F2 OOS; permutation p=0.156-0.534).
- In full ET-aligned Dec-2026 F3 (21 dates, 57,450 legs), sample cross-sport residual correlations collapse to ~0.002 and Ledoit-Wolf shrinkage=1.0 shrinks all off-diagonals to 0.000 (perm p=1.0), directly confirming the counterargument.
- LW shrinkage therefore pulls the covariance toward the identity and produces no robust OOS CVaR reduction >=20% at matched E[log W] with BH/Holm q<=0.05.
- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).
