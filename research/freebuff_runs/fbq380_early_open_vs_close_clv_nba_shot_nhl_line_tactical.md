# FBQ-380 — Early-Open vs Close CLV with NBA Shot-Profile/Scheme and NHL Line-Matching/PP Tactical Residuals

**Verdict: NO EDGE**

## Scope and design
- Read-only `data/odds_hist.db` (`file:...?mode=ro`) multi-snapshot prop lines for NBA and NHL; Early >6h, Mid 2–6h, Close <1h; main line = max distinct books at earliest early snapshot, require nbooks_open >= 2; same-line close consensus.
- F1: train 2023-24 closing fallback -> test 2024-25 opening. F2: train 2023-24 closing + 2024-25 opening -> test 2025-26 opening. Zero gid/date overlap; Nov 28–29 excluded.
- NBA: FBQ-365 causal 5D player shot-profile × 6D opponent scheme bilinear FM (rank=2, lam=10), separate models for pts/tpm; primary candidate pools pts+tpm.
- NHL: FBQ-366 timestamped EB player/team features, primary variant `nhl_line_pp` (home/away line matching + PP-unit/PK interaction); early coverage only SOG.
- B=1000 gid- and date-clustered bootstrap; BH+Holm multiplicity; exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`.
- Gate: DEPLOYABLE FIX requires positive mean signed CLV and positive model-residual/close-move correlation with both gid/date CIs > 0 and BH q <= 0.05, plus dBrier < 0 and dLogLoss < 0 vs B1_open with both cluster CIs < 0 and BH q <= 0.05, in both F1/F2. EDGE additionally requires positive strict fee-adjusted opening ROI with both cluster CIs > 0 and BH q <= 0.05 in both folds. F3 zero-refit real Kalshi is reported as the forward check.

## Snapshot coverage
- Valid odds rows: 534,480; early >6h: 27,990 (first-per-book/line dedup: 22,113); mid 2–6h: 1,682; close <1h: 500,820.
- Valid rows by sport/market: basketball_nba|player_assists=89,058, basketball_nba|player_points=144,072, basketball_nba|player_rebounds=121,623, basketball_nba|player_threes=115,369, icehockey_nhl|player_points=22,881, icehockey_nhl|player_shots_on_goal=41,477.
- Early rows by sport/season: basketball_nba|2024-25=7,047, basketball_nba|2025-26=11,259, icehockey_nhl|2024-25=2,088, icehockey_nhl|2025-26=4,457, icehockey_nhl|2026-27=3,139.
- Mid rows by sport/season: basketball_nba|2024-25=143, basketball_nba|2025-26=1,539.

| Sport | Season | Main rows | Games | Dates | Same-line close | With mid | nbooks_open<=3 | nbooks_open>=4 | Markets |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| basketball_nba | 2024-25 | 844 | 37 | 37 | 692 | 18 | 112 | 732 | player_points:447, player_threes:397 |
| basketball_nba | 2025-26 | 1,370 | 60 | 60 | 1,102 | 150 | 229 | 1,141 | player_points:759, player_threes:611 |
| icehockey_nhl | 2024-25 | 295 | 22 | 22 | 295 | 0 | 13 | 282 | player_shots_on_goal:295 |
| icehockey_nhl | 2025-26 | 522 | 37 | 37 | 519 | 0 | 23 | 499 | player_shots_on_goal:522 |
| icehockey_nhl | 2026-27 | 626 | 40 | 14 | 623 | 0 | 187 | 439 | player_shots_on_goal:626 |

## Primary walk-forward results
| Candidate | Fold | n test | n CLV pairs | Mean signed CLV c | gid CI | date CI | CLV corr | dBrier vs B1_open | dLogLoss | Strict ROI (n) |
|---|---|---:|---:|---:|---|---|---|---:|---:|---|
| NBA_FM | F1 | 766 | 673 | 0.0854 | [-0.197, 0.331] | [-0.166, 0.321] | 0.0392 | 0.001226 | 0.002470 | -10.02% (96) |
| NBA_FM | F2 | 1,243 | 1,056 | 0.1080 | [-0.113, 0.322] | [-0.110, 0.295] | 0.0705 | 0.000566 | 0.001153 | -4.87% (88) |
| NHL_line_pp | F1 | 291 | 291 | -0.0243 | [-0.185, 0.126] | [-0.193, 0.138] | 0.0652 | -0.000509 | -0.001006 | 106.40% (2) |
| NHL_line_pp | F2 | 504 | 501 | -0.1823 | [-0.331, -0.018] | [-0.343, -0.015] | -0.0402 | -0.001388 | -0.002894 | 97.64% (1) |

## F3 zero-refit Dec-2026 real Kalshi
- NBA: raw unique legs=778, settled/liquid/dedup=577, dates=4, n_trade_strict=3, n_trade_prefee=35; exact-fee strict ROI=0.18110236220472445, all-legs ROI=-0.009555559862772095.
- NHL: strict real Kalshi points n=58, dates=2, n_trade_strict=7; exact-fee strict ROI=-0.024390243902439046, all-legs ROI=-0.029864941982119083.
- Note: NHL real Kalshi Dec-2026 available stream is KXNHLPTS points only; the historical early-window NHL confirmatory model is SOG. NBA F3 reb/ast use closing-fallback models because no early snapshots exist.

## Verification and caveats
- Multiplicity: primary family planned=40, finite=38, BH q<=0.05=0, Holm p<=0.05=2.
- F1 has no 2023-24 early opening lines; it is a closing-trained transfer test. Mid 2–6h coverage is sparse (few NBA rows, zero NHL), so mid diagnostics are descriptive only.
- Opening ROI uses mean vig-inclusive opening ask across books plus exact Kalshi-style fee; strict selection requires model side probability > ask + fee. Lenient threshold 0.02 sensitivity is in JSON.
- All artifacts are research-only; no bets, APIs, live processes, secrets, or git push.

## Artifacts
- `fbq380_early_open_vs_close_clv_nba_shot_nhl_line_tactical.py`
- `fbq380_early_open_vs_close_clv_nba_shot_nhl_line_tactical.json`
- `fbq380_early_open_vs_close_clv_nba_shot_nhl_line_tactical.md`
