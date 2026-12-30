# FBQ-FS-20261229-1633-0107 — Positive-correlation stacks V: cross-sport player-prop pairs, period quarter/NHL completion stacks, NHL prop+period hybrids, and NCAAB game stacks (walk-forward)
**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; research only).

Generated: 2026-12-30T01:50:52.129500+00:00; runtime 18.23s. Prior family best: MA-03 `1H total NO + 1Q total NO`. New pre-registered variants: 17 period + 8 book prop pair + 2 F3 NHL teammate + 3 F3 NHL hybrid + 4 NCAAB book game = 34. Every tested variant and fold is in `research/freebuff_runs/fbq_fs_20261229_1633_0107_poscorr_work/multiple_testing_ledger.csv` (266 rows).

## 1. Strongest counterargument first
- **No variant survived the full gate.** Raw-gate winners with n>=50, >=15 dates, real-ask ROI>0 at both h=1 and h=0.834, date-cluster t>=3.0, global BH q<=0.05, game+date cluster CI lower>0 and Brier skill>0: **0 / 22** primary OOS real-ask variants. Final certified winners after blind check: **0**.
- **Independence-product pricing is not a real combo quote.** There is no real same-game 2-4 leg combo/RFQ quote panel for these pairs. Joint lift over the product of single-leg asks is a dependence diagnostic; under the conservative RFQ haircut h=0.834 the product-benchmark ROI is negative for every period and hybrid variant; the only real-ask cell positive at h=0.834 is exploratory Q35_NHL_TEAM_PTS_OO (below the 15-date gate). Break-even h is reported for every real-ask OOS variant.
- **Book panels are real-vig, not Kalshi real asks, and carry no ROI claim.** NFL/NHL player-prop pairs (Q27-Q34) and NCAAB game stacks (N09-N12) use real-vig book contract `book_contract` / `book_game_contract` rows (fair sums to 1, ask includes vig); `translated_main_fair` rows used = 0. They test dependence and calibration only; no taker/maker ROI or EDGE claim is made from them.
- **Post-game near-miss subsets are diagnostic, not tradable signals.** Conditioning on |actual-line|=0.5 or a 0.5 missed over uses final results; reported only because the task requested near-miss and inverse-side checks.
- **Multiple testing is large.** 266 ledger rows; 120 formal fold/OOS rows; global BH q<=0.05 passes: lift **10**, ROI **0**. Lift significance does not imply fee-/haircut-positive ROI. All global lift passes are on the book panels and F3 hybrid folds.
- **Closest period variant (not certified): `P89_2Q4Q_SPREAD_SAME_NO`** — OOS n=254 over 25 dates / 137 games: lift **1.011**, product-benchmark ROI **+1.51%** at h=1 and **-16.04%** at h=0.834, break-even h=0.985, date-cluster t=1.28. No period variant passed; no period EDGE claim.
- **Strongest cross-sport dependence (book panel, no ROI claim): `Q27_NFL_RECYDS_REC_OO`** — F2 n=2355 over 48 dates / 195 games: realized lift **1.683**, fair-product lift **1.530**, date-cluster 95% CI [1.612, 1.750], q_lift_panel=0.0010. Real-vig book prices only; no real Kalshi ask ROI claim.
- **Strongest cross-sport dependence (book panel, no ROI claim): `Q28_NFL_RECYDS_REC_UU`** — F2 n=2355 over 48 dates / 195 games: realized lift **1.553**, fair-product lift **1.698**, date-cluster 95% CI [1.505, 1.607], q_lift_panel=0.0010. Real-vig book prices only; no real Kalshi ask ROI claim.
- **Closest F3 NHL teammate variant (exploratory, not certified): `Q35_NHL_TEAM_PTS_OO`** — OOS n=108 over 9 dates / 60 games: lift **2.000**, product-benchmark ROI **+45.43%** at h=1 and **+21.37%** at h=0.834, break-even h=0.687, date-cluster t=1.03, q_lift=0.0927, q_roi=1.0000. F3 NHL has only 14 dates (OOS 9 dates) so it fails the 15-date gate by design; no EDGE claim.
- **Closest F3 NHL hybrid variant (exploratory, not certified): `H11_NHLPTS_3PTOT_OO`** — OOS n=393 over 9 dates / 48 games: lift **1.048**, product-benchmark ROI **-6.55%** at h=1 and **-21.78%** at h=0.834, date-cluster t=-0.60. Hybrid OOS uses 9 of 14 F3 NHL dates (below the 15-date gate); no hybrid EDGE claim.
- **NCAAB book game stacks show no dependence:** best lift 1.000 (fair-product lift 0.983) on 6258 OOS pairs over 179 dates. No edge.

## 2. Data, coverage and guardrails
- **Period panel (real Kalshi asks):** 61,484 tickers after spread<=0.05 over 49 ET dates (2026-11-06..2026-12-26); selected legs: main 85–95c = 9,267 (one per game x family x team x side closest to 88c); winner 60–95c = 3,079 (wider band pre-registered, target 85c, TIE excluded). ET slate dates come from close_time UTC -> America/New_York in the loader; no raw UTC slicing; Nov 28–29 rows = 0; max date 2026-12-26 <= 2026-12-26. Actual period map entries loaded from _panel_2026.pkl = 466 (NBA box periods; NHL period totals have no actual map).
- **F3 panel (Dec-2026 real Kalshi asks):** 57,566 side-rows, 28,827 tickers, 858 games, 18 ET dates (2026-12-03..2026-12-25); ET-date mismatch rows = 0; Nov 28–29 rows = 0; max spread 0.05; hits binary = True; quote_time_log snapshots=619, results.jsonl binary rows=35017; coverage gate (>=15 dates, >=23k tickers, >=23k results) = **True**.
- **F3 NHL player-points panel:** 4,241 side-rows, 2,121 tickers, 99 games, 14 ET dates (2026-12-03..2026-12-21); selected single rung per game x player x side (ask in [0.20,0.80], closest to 0.50) = 1,556; ticker-code team parse coverage = 100.00%; pid/actual box-match = 1533/1556.
- **Book prop panel (NFL/NHL, real-vig book contract):** source `fs_parlay_legs.parquet redacted to real-vig book_contract rows only; translated_main_fair rows used=0`; rows by sport {'NCAAB': 68286, 'NFL': 82076, 'NHL': 20302}; main lines joined YES/NO = 25,416; selected side-legs = 50,832; markets={'player_reception_yds': 42290, 'player_rush_yds': 20210, 'player_receptions': 19576, 'player_points': 10662, 'player_shots_on_goal': 9640}; seasons={'2025-26': 35354, '2024-25': 33720, '2023-24': 33304}; dates 2023-09-07..2026-04-16 <= 2026-12-26.
- **NCAAB book game panel (real-vig book game contract):** source `fs_parlay_legs.parquet redacted to real-vig book_game_contract rows only; translated_main_fair rows used=0`; 68,286 rows, 11,511 games, 11,476 spread games, 11,496 total games, seasons={'2024-25': 34342, '2025-26': 33944}, dates 2024-11-04..2026-04-06 <= 2026-12-26.
- **Compute offload (CoS-108):** heavy joins/walk-forward/cluster bootstraps ran on Agent37 Tier 2 sandbox (`agent37_env=True`); local box only staged compact read-only inputs (5.36 MB) and ran frozen_evaluator logging/report formatting.
- **Guardrails:** zero bets/orders/APIs; zero SQLite opened; real Kalshi asks only for period/F3 panels; exact taker fee for real-ask panels; no synthetic asks; `translated_main_fair` used=0; no maker-priced ROI/EDGE claim (maker simulator not applicable); all outputs under `research/freebuff_runs/`; raw prediction parquet and staged input copies deleted after finalize.

## 3. Period-market variants — pooled walk-forward OOS (real asks)
OOS = last 60% of the 49 period date blocks (3 expanding folds F1/F2/F3 inside it); train = earlier dates. ROI columns use the independence-product benchmark (not a real combo quote); ROI h=0.834 is the conservative RFQ retention stress. `q_lift` = global BH q across all formal rows; `q_roi` = global BH q across formal real-ask rows.

| variant | k | n | dates | games | joint | lift | ROI h=1 | ROI h=.834 | break-even h | date t | q lift | q ROI | Brier skill |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P77_NHL1P2P_TOT_YES | 2 | 141 | 26 | 141 | 0.738 | 1.004 | -7.70% | -22.26% | 1.088 | -0.80 | 0.8864 | 1.0000 | 0.006 |
| P78_NBA4Q_TOT_4LEG_YES | 4 | 112 | 24 | 112 | 0.607 | 0.995 | -4.23% | -19.55% | 1.047 | -0.18 | 0.9068 | 1.0000 | n/a |
| P79_NBA4Q_TOT_4LEG_NO | 4 | 120 | 23 | 120 | 0.567 | 1.006 | -8.62% | -23.31% | 1.103 | -0.67 | 0.8864 | 1.0000 | -0.001 |
| P80_1Q2Q4Q_TOT_3LEG_YES | 3 | 114 | 24 | 114 | 0.675 | 0.971 | -5.32% | -20.26% | 1.057 | -0.64 | 1.0000 | 1.0000 | 0.007 |
| P81_1Q2Q4Q_TOT_3LEG_NO | 3 | 129 | 25 | 129 | 0.698 | 1.021 | -1.47% | -17.02% | 1.015 | 0.38 | 0.6580 | 1.0000 | -0.085 |
| P82_1Q3Q4Q_TOT_3LEG_YES | 3 | 121 | 25 | 121 | 0.678 | 0.989 | -4.89% | -19.90% | 1.053 | -0.50 | 1.0000 | 1.0000 | -0.004 |
| P83_1Q3Q4Q_TOT_3LEG_NO | 3 | 130 | 26 | 130 | 0.638 | 0.999 | -8.85% | -23.24% | 1.098 | -0.90 | 0.8864 | 1.0000 | 0.001 |
| P84_2Q3Q4Q_TOT_3LEG_YES | 3 | 118 | 25 | 118 | 0.703 | 1.018 | -1.60% | -17.13% | 1.017 | 0.26 | 0.6580 | 1.0000 | n/a |
| P85_2Q3Q4Q_TOT_3LEG_NO | 3 | 126 | 24 | 126 | 0.635 | 0.992 | -9.67% | -23.93% | 1.108 | -0.84 | 1.0000 | 1.0000 | -0.007 |
| P86_1Q3Q_SPREAD_SAME_NO | 2 | 271 | 26 | 147 | 0.734 | 0.993 | -7.30% | -23.00% | 1.083 | -1.11 | 1.0000 | 1.0000 | 0.007 |
| P87_1Q4Q_SPREAD_SAME_NO | 2 | 261 | 26 | 144 | 0.759 | 0.986 | -4.48% | -20.65% | 1.048 | -0.94 | 1.0000 | 1.0000 | 0.004 |
| P88_2Q3Q_SPREAD_SAME_NO | 2 | 267 | 26 | 145 | 0.757 | 1.002 | -4.72% | -20.83% | 1.051 | -0.67 | 0.8864 | 1.0000 | -0.005 |
| P89_2Q4Q_SPREAD_SAME_NO | 2 | 254 | 25 | 137 | 0.807 | 1.011 | +1.51% | -16.04% | 0.985 | 1.28 | 0.5259 | 1.0000 | -0.004 |
| P90_1H3Q_SPREAD_SAME_NO | 2 | 286 | 27 | 155 | 0.741 | 1.010 | -6.26% | -21.05% | 1.069 | -1.87 | 0.5975 | 1.0000 | 0.005 |
| P91_1H4Q_SPREAD_SAME_NO | 2 | 277 | 27 | 151 | 0.780 | 1.009 | -1.58% | -17.81% | 1.016 | -1.48 | 0.6190 | 1.0000 | -0.007 |
| P92_1Q4Q_WIN_SAME_NO | 2 | 50 | 18 | 50 | 0.280 | 1.000 | -34.64% | -45.08% | n/a | -0.63 | 0.8864 | 1.0000 | n/a |
| P93_3Q4Q_WIN_SAME_NO | 2 | 57 | 25 | 57 | 0.193 | 0.676 | -52.49% | -60.05% | n/a | -2.30 | 1.0000 | 1.0000 | n/a |

- All new period stacks are near-independence: OOS lifts 0.97–1.02; product-benchmark ROI is negative at h=1 except P89 (+1.5%, h=.834 -16.0%, t=1.28), and every variant is negative at h=.834. Two same-team winner-NO cells are small-n (n=50–57) and negative.

## 4. Cross-sport historical book prop pairs (NFL/NHL, real-vig book, no real-ask ROI)
Walk-forward by season: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Same-player same-side pairs (both over / both under) selected at the main line (YES fair closest to 0.50). `p` = real-vig book fair (fair sums to 1 across YES/NO). No real Kalshi ask exists for these pairs in Dec-2026; ROI is deliberately not computed and no ROI/EDGE claim is made.

| variant | sport | F1 n | F1 lift | F2 n | F2 dates | F2 lift | F2 fair-prod lift | F2 date CI | F2 q lift | Brier skill |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| Q27_NFL_RECYDS_REC_OO | NFL | 2151 | 1.608 | 2355 | 48 | 1.683 | 1.530 | [1.612, 1.750] | 0.0010 | 0.066 |
| Q28_NFL_RECYDS_REC_UU | NFL | 2151 | 1.568 | 2355 | 48 | 1.553 | 1.698 | [1.505, 1.607] | 0.0010 | 0.110 |
| Q29_NFL_RECYDS_RUSHYDS_OO | NFL | 656 | 1.065 | 673 | 48 | 1.007 | 0.895 | [0.923, 1.108] | 0.5580 | 0.001 |
| Q30_NFL_RECYDS_RUSHYDS_UU | NFL | 656 | 1.054 | 673 | 48 | 1.006 | 1.124 | [0.933, 1.074] | 0.5580 | 0.005 |
| Q31_NFL_REC_RUSHYDS_OO | NFL | 613 | 1.002 | 660 | 48 | 0.963 | 0.872 | [0.897, 1.030] | 0.8876 | 0.005 |
| Q32_NFL_REC_RUSHYDS_UU | NFL | 613 | 1.002 | 660 | 48 | 0.970 | 1.066 | [0.914, 1.021] | 0.8876 | 0.001 |
| Q33_NHL_PTS_SOG_OO | NHL | 1296 | 1.126 | 1322 | 92 | 1.163 | 1.003 | [1.100, 1.229] | 0.0010 | -0.001 |
| Q34_NHL_PTS_SOG_UU | NHL | 1296 | 1.111 | 1322 | 92 | 1.120 | 1.282 | [1.074, 1.166] | 0.0010 | 0.019 |

- **Positive dependence is real for same-player NFL reception yards + receptions** (OO lift 1.61 F1 / 1.68 F2; UU 1.57 / 1.55) and **NHL points + shots on goal** (OO 1.13 / 1.16; UU 1.11 / 1.12). NFL reception yards + rush yards and receptions + rush yards are near-independent (0.96–1.07), as expected for largely disjoint rushing/receiving roles or zero-sum backfield touches. These are dependence/calibration results only.

## 5. F3 Dec-2026 NHL same-team top-2-by-line player points pairs (real Kalshi asks; exploratory)
Within each (date, game, team), top-2 players by line, both OVER or both UNDER, one rung per game x player x side closest to 0.50 ask in [0.20,0.80]. F3 NHL covers 14 ET dates (OOS last 9 dates, below the 15-date raw gate by design).

| variant | n | dates | games | joint | lift | ROI h=1 | ROI h=.834 | break-even h | date t | q lift | q ROI | Brier skill |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q35_NHL_TEAM_PTS_OO | 108 | 9 | 60 | 0.120 | 2.000 | +45.43% | +21.37% | 0.687 | 1.03 | 0.0927 | 1.0000 | 0.025 |
| Q36_NHL_TEAM_PTS_UU | 97 | 9 | 59 | 0.577 | 1.126 | +8.08% | -9.21% | 0.922 | 0.81 | 0.1499 | 1.0000 | 0.005 |

- Q35 OO shows lift ~2.0 on a small OOS sample (108 pairs / 9 dates) and positive product-benchmark ROI, but date-cluster t=1.03 (<3.0), only 9 OOS dates (<15), and product-of-asks is not a real combo quote. Prior NHL same-team points-pair work (FBQ-884/FBQ-908/FBQ-936) found pooled real-vig lift ~1.04 and no edge; this small F3 slice is exploratory and not certified.

## 6. F3 NHL player points + period total hybrids (real Kalshi asks; exploratory)
Same-game pair: one F3 NHL player points OVER leg (closest to 0.50 ask) + one NHL period-total OVER leg (main 85–95c band, closest to 88c), matched by game token and ET date. Period quotes are earlier than F3 prop quotes. F3 NHL covers 14 dates (OOS last 9 dates, below the 15-date gate).

| variant | n | dates | games | joint | lift | ROI h=1 | ROI h=.834 | break-even h | date t | q lift | q ROI | Brier skill |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| H09_NHLPTS_1PTOT_OO | 378 | 9 | 42 | 0.235 | 1.047 | -15.25% | -29.09% | 1.182 | -0.03 | 0.5997 | 1.0000 | 0.001 |
| H10_NHLPTS_2PTOT_OO | 508 | 9 | 60 | 0.246 | 1.100 | -12.62% | -26.87% | 1.146 | -0.39 | 0.0420 | 1.0000 | -0.008 |
| H11_NHLPTS_3PTOT_OO | 393 | 9 | 48 | 0.270 | 1.048 | -6.55% | -21.78% | 1.071 | -0.60 | 0.5259 | 1.0000 | 0.001 |

- Lifts are 1.05–1.10 but all OOS ROI h=1 and h=.834 are negative; no edge claim.

## 7. NCAAB historical real-vig book game stacks (no real-ask ROI)
Same-game favorite-spread + total stacks from real-vig `book_game_contract` rows (2024-25..2025-26; expanding date walk-forward over 298 dates, OOS last 179 dates). FAV = favorite covers (negative line side), DOG = opposite; OVER/UNDER = total side. No real Kalshi ask; dependence/calibration only.

| variant | n | dates | games | joint | lift | fair-prod lift | date t | Brier skill |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| N09_NCAAB_FAVSPREAD_TOT_YY | 6258 | 179 | 6258 | 0.246 | 1.000 | 0.983 | n/a | -0.001 |
| N10_NCAAB_FAVSPREAD_TOT_YN | 6258 | 179 | 6258 | 0.256 | 1.000 | 1.022 | n/a | -0.000 |
| N11_NCAAB_FAVSPREAD_TOT_NY | 6258 | 179 | 6258 | 0.244 | 1.000 | 0.977 | n/a | 0.000 |
| N12_NCAAB_FAVSPREAD_TOT_NN | 6258 | 179 | 6258 | 0.254 | 1.000 | 1.018 | n/a | -0.000 |

- All four NCAAB cells are at independence (lift 1.000); favorite-cover and total are essentially uncorrelated in this real-vig panel.

## 8. Calibration, leakage checks and out-of-sample discipline
- **Calibration (train-fitted log-lift on independence product; Brier skill vs real-ask market product for real-ask panels, vs fair product for book panels):**

| panel | fold | variants | mean Brier skill | median Brier skill | frac skill>0 | mean ECE | mean slope |
|---|---|---:|---:|---:|---:|---:|---:|
| book_game | OOS | 4 | -0.000 | -0.000 | 0.25 | 0.008 | 0.086 |
| book_props | F1 | 8 | 0.021 | 0.002 | 0.75 | 0.021 | 0.167 |
| book_props | F2 | 8 | 0.026 | 0.005 | 0.88 | 0.020 | 0.183 |
| f3_nhl_hybrid | OOS | 3 | -0.002 | 0.001 | 0.67 | 0.029 | 0.223 |
| f3_nhl_team | OOS | 2 | 0.015 | 0.015 | 1.00 | 0.057 | 0.122 |
| period | OOS | 13 | -0.006 | -0.001 | 0.46 | 0.040 | 0.117 |

- Calibration rows count = 38; bins are in `calibration_bins.csv`. Book panels and period/NHL real-ask cells show near-zero or negative Brier skill vs the product baseline; high realized lift alone does not translate into probability skill because the product baseline already includes fees/vig. Calibration was skipped for 4 period variants (P78_NBA4Q_TOT_4LEG_YES, P84_2Q3Q4Q_TOT_3LEG_YES, P92_1Q4Q_WIN_SAME_NO, P93_3Q4Q_WIN_SAME_NO) because their OOS training slice had <20 pairs (pre-registered minimum); their OOS results and ledger rows are present, and their OOS `p_model` passed to frozen_evaluator falls back to the independence-product baseline, so no fitted calibration lift is claimed for them.
- **Leakage checks:** period chronological clean / no shared gids = True / True; F3 NHL team clean / no shared gids = True / True; F3 NHL hybrid clean / no shared gids = True / True; NCAAB book clean / no shared gids = True / True; hist train before test = True; F3 after history = True; max date used = 2026-12-26; post-tip or holdout used = False.
- **Out-of-sample split:** period = 49 ET dates, expanding folds F1/F2/F3 + OOS last 60% (29 dates); book props = season walk-forward F1 2024-25 / F2 2025-26; F3 NHL teammate/hybrid = 14 F3 dates, OOS last 9 dates (below 15-date gate); NCAAB book = 298 dates, OOS last 179 dates. All primary OOS real-ask rows are in `primary_rows` of `results.json`.

## 9. Near-miss lines and inverse side (post-game diagnostics only)
- **Ledger rows:** 108 near-miss rows across panels {'period': 56, 'book_props_F2': 32, 'f3_nhl_hybrid': 12, 'f3_nhl_team': 8}, each evaluated on both the original side and the inverse side (flipped outcomes; side prices using 1-bid for real asks). `near_miss_any` = any leg landed |actual-line|=0.5; `near_miss_missed_over` = actual=line-0.5. Near-miss rows are marked `post_game_diagnostic=True`; BH q<=0.05 on near-miss lift = 28, a post-game selection artifact and not a tradable signal.
- **Availability:** NBA period line variants use `_panel_2026.pkl` period actuals; F3 NHL player-point actuals come from `nhl_box` matched via ticker->pid/date (selected legs with actual 1533/1556); F3 NHL teammate pairs have both legs joined for 173/173 (OO) and 156/156 (UU) rows. Limitations: (1) P77_NHL1P2P_TOT_YES has no near-miss line actual (derived period panel has no NHL period-score map), so its near-miss rows = 0; (2) H09-H11 hybrid near-miss uses the player leg only because NHL period-total actuals are not in the derived map (leg-2 actual join = 0); (3) NCAAB book game stacks have no line-level actual in the derived book panel, so near-miss is not evaluated there; (4) winner same-team period variants have no line-based near-miss definition.

## 10. Red-team summary and next branch
- **Cross-sport positive dependence is real only where mechanistic, and is not an edge by itself.** Same-player NFL reception yards + receptions (lift ~1.6 across F1/F2) and NHL points + SOG (lift ~1.13–1.16) show genuine positive dependence, and NBA period quarter-total stacks show near-independence (lifts 0.97–1.02, OOS ROI negative at h=.834); NCAAB favorite-spread + total is independence (lift ~1.000). With real Kalshi asks, exact taker fees plus the h=.834 RFQ stress erase product-benchmark ROI (0 raw gate winners; 0 global BH ROI q<=0.05).
- **Q35_NHL_TEAM_PTS_OO is exploratory only:** small F3 NHL sample (OOS n=108 / 9 dates), lift ~2.0, date t=1.03, fails date-count/t gates; prior NHL same-team points-pair studies (FBQ-884/908/936) found pooled lift ~1.04 and no edge. Needs >=15 real-ask dates and real combo quotes.
- **Book panels cannot support ROI claims:** NFL/NHL/NCAAB `book_contract`/`book_game_contract` fair values are real-vig, but they are not Kalshi asks; they are used only for dependence/calibration. `translated_main_fair` rows used = 0.
- **Limitations:** (1) no real same-game combo/RFQ quote panel, so product-of-single-leg asks is only a dependence benchmark; (2) different sample windows across panels (period 49 dates, F3 NHL 14 dates, book props 3 seasons, NCAAB 2 seasons); (3) hybrid mixes earlier period quotes with later prop quotes; (4) multiple testing: 266 ledger rows, 120 formal rows, 22 primary OOS rows; (5) 4-leg product cost is small, which mechanically magnifies ROI variance.
- **Next branch:** obtain real same-game combo/RFQ quotes or a correlated-leg fee/haircut model; extend Dec-2026 F3 NHL/period coverage beyond 15 ET dates; test NFL reception yards + receptions on real Kalshi asks if a real-ask panel exists; keep book-panel dependence work clearly separated from ROI claims.

## 11. Files
- Report: `research/freebuff_runs/FBQ-FS-20261229-1633-0107_positive_corr_stacks_v5.md`
- Study script: `research/freebuff_runs/fbq_fs_20261229_1633_0107_poscorr_study.py`
- Finalize script: `research/freebuff_runs/fbq_fs_20261229_1633_0107_poscorr_finalize.py`
- Input staging script: `research/freebuff_runs/fbq_fs_20261229_1633_0107_poscorr_stage_inputs.py`
- Results JSON: `research/freebuff_runs/fbq_fs_20261229_1633_0107_poscorr_work/results.json`
- Ledger CSV: `research/freebuff_runs/fbq_fs_20261229_1633_0107_poscorr_work/multiple_testing_ledger.csv`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261229_1633_0107_poscorr_work/calibration_summary.csv`
- Calibration bins: `research/freebuff_runs/fbq_fs_20261229_1633_0107_poscorr_work/calibration_bins.csv`
- Frozen-evaluator evals: `research/freebuff_runs/fbq_fs_20261229_1633_0107_poscorr_work/evals/eval_*.json`
- Temp prediction CSV/parquet, agent37 output raw directory, and staged input copies deleted after frozen_evaluator logging (disk hygiene); shared input parquet files were not modified.
