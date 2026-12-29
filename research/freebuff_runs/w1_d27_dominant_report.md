# W1-D27 — Dominant-side alt spreads and moneylines (NBA / NFL / NHL)

**Verdict: NO DEPLOYABLE EDGE. No sport-specific rule made money reliably out of sample after Kalshi fees and multiple-testing correction.**

Research only. No bets, no trading APIs, no live code or model changes, no git commit/push. All new files are written inside `research/freebuff_runs/` with the `w1_d27_dominant_` prefix. Read-only use of derived parquets and one read-only audit of `data/odds_hist.db?mode=ro` (ends 2026-10-21; no Dec-2026 rows). Hard cutoff `et_date <= 2026-12-26`.

Generated: 2026-12-27T21:17:45+00:00

## 1. Exact rules tested and out-of-sample result

All ROI below uses **real executable Kalshi asks**, exact Kalshi taker fees, one snapshot per contract (last valid pregame quote within 2 hours of tip), and walk-forward dominance models. Bands are `85-90c = 0.85 <= ask < 0.90` and `90-95c = 0.90 <= ask < 0.95`. Date split: train `et_date <= 2026-12-12`; test `2026-12-13..2026-12-26`.

**No sport has a rule that is positive in both full walk-forward and test periods with BH support.** The exact rule families tested per sport were:

- **NBA:** dominant-side ML (favorite ML) — 85-90c: n=24, hit=0.917, ask=0.868, ROI=+4.3%, test n=2, test ROI=+12.5%, q=1; 90-95c: n=9, hit=1.000, ask=0.909, ROI=+9.0%, test n=0, test ROI=-, q=3.53e-06 | conservative favorite alt spread (favorite -1.5/-2.5 or favorite +1.5) — 85-90c: n=11, hit=0.909, ask=0.869, ROI=+3.4%, test n=9, test ROI=+1.1%, q=1; 90-95c: n=2, hit=1.000, ask=0.910, ROI=+8.8%, test n=1, test ROI=+7.6%, q=0.479 | underdog cushion (dog spread, handicap >= 10.5 NBA/NFL or >= 2.5 NHL) — 85-90c: n=186, hit=0.866, ask=0.871, ROI=-1.8%, test n=117, test ROI=-0.9%, q=1; 90-95c: n=261, hit=0.877, ask=0.923, ROI=-5.9%, test n=174, test ROI=-5.0%, q=0.148.
- **NFL:** dominant-side ML (favorite ML) — 85-90c: n=8, hit=0.875, ask=0.863, ROI=+0.1%, test n=0, test ROI=-, q=1; 90-95c: n=4, hit=1.000, ask=0.922, ROI=+7.3%, test n=1, test ROI=+6.5%, q=0.0314 | conservative favorite alt spread (favorite -1.5/-2.5 or favorite +1.5) — 85-90c: n=1, hit=0.000, ask=0.870, ROI=-100.0%, test n=1, test ROI=-100.0%, q=1; 90-95c: n=6, hit=1.000, ask=0.917, ROI=+8.0%, test n=3, test ROI=+7.6%, q=0.284 | underdog cushion (dog spread, handicap >= 10.5 NBA/NFL or >= 2.5 NHL) — 85-90c: n=46, hit=0.891, ask=0.868, ROI=+1.5%, test n=29, test ROI=+9.8%, q=1; 90-95c: n=34, hit=0.941, ask=0.919, ROI=+1.4%, test n=22, test ROI=+2.9%, q=1.
- **NHL:** dominant-side ML (favorite ML) — 85-90c: n=0; 90-95c: n=0 | conservative favorite alt spread (favorite -1.5/-2.5 or favorite +1.5) — 85-90c: n=36, hit=0.944, ask=0.866, ROI=+7.8%, test n=9, test ROI=-10.7%, q=0.479; 90-95c: n=11, hit=0.909, ask=0.913, ROI=-1.3%, test n=1, test ROI=+7.6%, q=1 | underdog cushion (dog spread, handicap >= 10.5 NBA/NFL or >= 2.5 NHL) — 85-90c: n=0; 90-95c: n=0.

The only BH q<=0.05 positives are tiny all-hit cells with n=6-19 (Section 5); they fail the n>=50 and >=5 date-cluster gate and are not actionable. The largest-n main rules (NBA and pooled underdog cushions) are negative. One NFL underdog-cushion cell at 85-90c is positive in full sample (+1.5%, n=46) and test (+9.8%, n=29) but its train ROI is -12.7%, it has only 8 date clusters, and BH q=1.0; it is not certified. The NHL favorite +1.5 alt at 85-90c is +7.8% full sample (n=36, q=0.48) but test ROI is -10.7% (n=9).

## 2. Strongest counterargument first

- **Multiple testing kills the small positives.** 108 variants were logged (56 non-empty); 7 have BH q<=0.05, every one of them is a small all-hit cell (n=6-19, 2-12 date clusters, zero-variance cluster t-statistics). No variant passes the predeclared certification gate (n>=50, >=5 date clusters, positive full and test ROI, q<=0.05).
- **Alt-spread quotes are December-only for NBA and NFL.** Real Kalshi NBA/NFL spread quotes exist only Dec 3-26 in local data (18 dates for NBA spreads, 8-10 for NFL cushions). Pre-December real Kalshi quotes add ML legs and NHL 1.5 puck-line legs, but ML legs at 85-95c are few (NBA ML 85-90c n=24, NFL ML 85-90c n=8).
- **The dominance rating barely beats the market.** Brier skill vs the Kalshi ask is near zero or negative for almost every variant; high-price legs already embed the market view. The model is not a new information edge.
- **Tickets do not rescue it.** After empirical RFQ haircuts, all cross-game ticket pools are negative at k>=3 except tiny one/two-date pools with no date clusters. See Section 6.

## 3. Data audit and guardrails

- **Real Kalshi game-market panel built:** 5,541 game-market side-legs (GAME + SPREAD) across 88 ET dates, 2026-09-24..2026-12-26. Sources: (a) `matchup_rating_work/panel_legs.parquet` built from the Dec-2026 `quote_time_log` pregame snapshots (Dec 3-26, 2,643 GAME/SPREAD legs at ask>=0.80); (b) local public Kalshi candlestick caches `research/strategy_lab/exp37_cache`, `exp40_cache` and `research/nhl/cos050_cos051_2026-12-22/candles` for dates <= 2026-12-02 (2,898 settled legs after canonical dedupe).
- **Additional Kalshi game-market sources checked:** `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` contains Dec 3-26 NBA/NFL/NHL GAME/SPREAD/TOTAL snapshots (same Dec window as the panel; already covered by quote_time_log). Public Kalshi candlestick caches provided the pre-December ML and NHL puck-line quotes. No Kalshi trading API was called; no external credentials touched.
- **Matched bands:** 85-90c: 615 legs / 53 dates / 285 games; 90-95c: 698 legs / 35 dates / 206 games. By arm, 85-90c: dominant ML 32, favorite alt 48, dog cushion 232; 90-95c: dominant ML 13, favorite alt 19, dog cushion 295 (includes all sports; per-sport split in Section 4).
- **Strictly pregame:** pregame last valid quote 0 < minutes_to_tip <= 120; UTC game timestamps converted to America/New_York ET slate dates; consensus close lines used only as pregame features; outcome settlement from final scores through 2026-12-26. No Dec 27+ or holdout rows were opened.
- **No synthetic-ask ROI claims:** every ROI uses a real Kalshi ask (taker). `translated_main_fair` and zero-vig rows were not used. No maker claim; `maker_fill_simulator.py` was not invoked because no maker-priced ROI/EDGE claim is made.
- **No forbidden files touched:** no `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, `:8787`, recorders, live models, or running processes. `odds_hist.db` opened only `?mode=ro` with `PRAGMA query_only=ON`. No git commit/push.

## 4. Dominant-side dominance rating and matched 85-90c / 90-95c comparison

Walk-forward expanding ridge margin model per sport, fitted only on games with `et_date < test_date`, using pregame features: sharp closing spread and devigged moneyline (`close_home_spread`, `close_p_home`), open-to-close line movement (`spread_move`, `p_move_home`), lagged team strength and home/away splits from prior games only (`net5/10/20_diff`, `off10_diff`, `def10_diff`, `win10_diff`, `home_split_diff`), rest/back-to-back (`rest_diff`, `b2b_diff`), and pregame availability (NBA injury-snapshot count differential Dec 3-26; NHL starting-goalie quality/backup pregame flags; NFL injury snapshots Dec 23-26 where present). Blowout risk is model P(favorite wins by more than 12.5 NBA / 10.5 NFL / 2.5 NHL).

Final standardized ridge weights (last fit, all games before 2026-12-27):

| feature | NBA | NFL | NHL |
|---|---|---|---|
| avail_diff_home | 0.021 | 0.433 | 0.121 |
| avail_known | -0.401 | 0.000 | -0.004 |
| b2b_diff | -0.061 | 0.340 | -0.011 |
| close_home_spread | 1.575 | 1.797 | 0.211 |
| close_p_home | -0.624 | -0.635 | -0.074 |
| close_total | 1.690 | 2.342 | 0.577 |
| def10_diff | 0.412 | 0.363 | 0.032 |
| goalie_backup_diff | -0.247 | -0.042 | -0.004 |
| goalie_diff | -0.228 | 0.000 | -0.092 |
| goalie_missing_any | -0.354 | -0.114 | -0.021 |
| home_split_diff | 0.997 | -0.069 | 0.070 |
| net10_diff | 0.078 | -0.617 | 0.123 |
| net20_diff | 1.080 | -0.118 | -0.029 |
| net5_diff | 0.076 | -0.232 | -0.054 |
| off10_diff | -1.312 | -0.338 | 0.023 |
| p_move_home | 1.117 | 0.936 | 0.015 |
| rest_diff | -1.331 | 1.309 | -0.068 |
| spread_move | -5.889 | -3.812 | 0.013 |
| win10_diff | -0.930 | -0.347 | 0.074 |

### 4.1 Matched-price arm comparison (baseline, no dominance filter)

| sport | arm | band | n | games | dates | hit | ask | fee ROI | t_game | t_date | p | BH q | train ROI | test n | test hit | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | A_ml | 85_90 | 24 | 24 | 19 | 0.917 | 0.868 | +4.3% | 0.66 | 0.67 | 0.508 | 1 | +3.6% | 2 | 1.000 | +12.5% |
| NBA | A_ml | 90_95 | 9 | 9 | 9 | 1.000 | 0.909 | +9.0% | 17.88 | 17.88 | 9.8e-08 | 3.53e-06 | +9.0% | 0 | - | - |
| NBA | A_fav_alt | 85_90 | 11 | 7 | 5 | 0.909 | 0.869 | +3.4% | 0.31 | 0.31 | 0.769 | 1 | +13.8% | 9 | 0.889 | +1.1% |
| NBA | A_fav_alt | 90_95 | 2 | 2 | 2 | 1.000 | 0.910 | +8.8% | 7.37 | 7.37 | 0.0858 | 0.479 | +10.0% | 1 | 1.000 | +7.6% |
| NBA | B_dog_cushion | 85_90 | 186 | 117 | 18 | 0.866 | 0.871 | -1.8% | -0.47 | -0.64 | 0.529 | 1 | -3.1% | 117 | 0.872 | -0.9% |
| NBA | B_dog_cushion | 90_95 | 261 | 117 | 18 | 0.877 | 0.923 | -5.9% | -1.75 | -2.77 | 0.0132 | 0.148 | -7.7% | 174 | 0.885 | -5.0% |
| NFL | A_ml | 85_90 | 8 | 8 | 7 | 0.875 | 0.863 | +0.1% | 0.01 | 0.01 | 0.994 | 1 | +0.1% | 0 | - | - |
| NFL | A_ml | 90_95 | 4 | 4 | 3 | 1.000 | 0.922 | +7.3% | 25.34 | 22.12 | 0.00204 | 0.0314 | +7.6% | 1 | 1.000 | +6.5% |
| NFL | A_fav_alt | 85_90 | 1 | 1 | 1 | 0.000 | 0.870 | -100.0% | - | - | - | 1 | - | 1 | 0.000 | -100.0% |
| NFL | A_fav_alt | 90_95 | 6 | 2 | 2 | 1.000 | 0.917 | +8.0% | 20.14 | 20.14 | 0.0316 | 0.284 | +8.4% | 3 | 1.000 | +7.6% |
| NFL | B_dog_cushion | 85_90 | 46 | 31 | 8 | 0.891 | 0.868 | +1.5% | 0.23 | 0.24 | 0.82 | 1 | -12.7% | 29 | 0.966 | +9.8% |
| NFL | B_dog_cushion | 90_95 | 34 | 27 | 10 | 0.941 | 0.919 | +1.4% | 0.32 | 0.37 | 0.717 | 1 | -1.3% | 22 | 0.955 | +2.9% |
| NHL | A_ml | 85_90 | 0 | 0 | 0 | - | - | - | - | - | - | 1 | - | 0 | - | - |
| NHL | A_ml | 90_95 | 0 | 0 | 0 | - | - | - | - | - | - | 1 | - | 0 | - | - |
| NHL | A_fav_alt | 85_90 | 36 | 36 | 29 | 0.944 | 0.866 | +7.8% | 1.77 | 1.74 | 0.0931 | 0.479 | +14.0% | 9 | 0.778 | -10.7% |
| NHL | A_fav_alt | 90_95 | 11 | 11 | 10 | 0.909 | 0.913 | -1.3% | -0.13 | -0.13 | 0.9 | 1 | -2.2% | 1 | 1.000 | +7.6% |
| NHL | B_dog_cushion | 85_90 | 0 | 0 | 0 | - | - | - | - | - | - | 1 | - | 0 | - | - |
| NHL | B_dog_cushion | 90_95 | 0 | 0 | 0 | - | - | - | - | - | - | 1 | - | 0 | - | - |

**Read:** Dominant-side ML and conservative favorite alt spreads are too rare at 85-95c to form a reliable sample in NBA/NFL (and are zero for NHL ML at 85-90c). NBA dog cushions at 90-95c are clearly negative (-5.9%, n=261, t_date=-2.77, q=0.148). NFL dog cushions are slightly positive for 85-90c and 90-95c in full sample but have only 8-10 date clusters, poor train ROI, and q=1.0. NHL favorite +1.5 at 85-90c is +7.8% full sample (n=36, t=1.74, q=0.48) but reverses to -10.7% in the 9-leg test period.

### 4.2 Arm subtypes (exact definitions)

| sport | arm | band | n | games | dates | hit | ask | fee ROI | t_date | BH q | test n | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | A_fav_spread_minus | 85_90 | 6 | 3 | 2 | 1.000 | 0.873 | +13.4% | 46.57 | 0.148 | 4 | +13.2% |
| NBA | A_fav_spread_minus | 90_95 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |
| NBA | A_fav_spread_plus | 85_90 | 5 | 5 | 4 | 0.800 | 0.864 | -8.6% | -0.48 | 1 | 5 | -8.6% |
| NBA | A_fav_spread_plus | 90_95 | 2 | 2 | 2 | 1.000 | 0.910 | +8.8% | 7.37 | 0.479 | 1 | +7.6% |
| NBA | B_dog_all | 85_90 | 186 | 117 | 18 | 0.866 | 0.871 | -1.8% | -0.64 | 1 | 117 | -0.9% |
| NBA | B_dog_all | 90_95 | 261 | 117 | 18 | 0.877 | 0.923 | -5.9% | -2.77 | 0.148 | 174 | -5.0% |
| NBA | B_dog_exact | 85_90 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |
| NBA | B_dog_exact | 90_95 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |
| NFL | A_fav_spread_minus | 85_90 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |
| NFL | A_fav_spread_minus | 90_95 | 4 | 2 | 2 | 1.000 | 0.910 | +8.8% | 14.73 | 0.328 | 2 | +8.2% |
| NFL | A_fav_spread_plus | 85_90 | 1 | 1 | 1 | 0.000 | 0.870 | -100.0% | - | 1 | 1 | -100.0% |
| NFL | A_fav_spread_plus | 90_95 | 2 | 2 | 2 | 1.000 | 0.930 | +6.5% | - | 1 | 1 | +6.5% |
| NFL | B_dog_all | 85_90 | 46 | 31 | 8 | 0.891 | 0.868 | +1.5% | 0.24 | 1 | 29 | +9.8% |
| NFL | B_dog_all | 90_95 | 34 | 27 | 10 | 0.941 | 0.919 | +1.4% | 0.37 | 1 | 22 | +2.9% |
| NFL | B_dog_exact | 85_90 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |
| NFL | B_dog_exact | 90_95 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |
| NHL | A_fav_spread_minus | 85_90 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |
| NHL | A_fav_spread_minus | 90_95 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |
| NHL | A_fav_spread_plus | 85_90 | 36 | 36 | 29 | 0.944 | 0.866 | +7.8% | 1.74 | 0.479 | 9 | -10.7% |
| NHL | A_fav_spread_plus | 90_95 | 11 | 11 | 10 | 0.909 | 0.913 | -1.3% | -0.13 | 1 | 1 | +7.6% |
| NHL | B_dog_all | 85_90 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |
| NHL | B_dog_all | 90_95 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |
| NHL | B_dog_exact | 85_90 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |
| NHL | B_dog_exact | 90_95 | 0 | 0 | 0 | - | - | - | - | 1 | 0 | - |

### 4.3 Blowout-risk veto

Veto rules tested: exclude legs when model blowout risk >= 0.20 (`br_veto20`) or >= 0.30 (`br_veto30`).

| sport | arm | band | filter | n | games | dates | hit | ask | p_model | fee ROI | t_date | BH q | test n | test hit | test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | B_dog_cushion | 85_90 | br_veto20 | 41 | 27 | 13 | 0.854 | 0.870 | 0.893 | -3.0% | -0.32 | 1 | 18 | 0.944 | +7.5% |
| NBA | B_dog_cushion | 85_90 | br_veto30 | 108 | 66 | 16 | 0.852 | 0.870 | 0.867 | -3.4% | -0.64 | 1 | 65 | 0.877 | -0.4% |
| NBA | B_dog_cushion | 90_95 | br_veto20 | 64 | 27 | 13 | 0.828 | 0.922 | 0.935 | -11.0% | -1.06 | 1 | 33 | 0.909 | -2.2% |
| NBA | B_dog_cushion | 90_95 | br_veto30 | 149 | 66 | 16 | 0.852 | 0.923 | 0.919 | -8.6% | -1.92 | 0.468 | 93 | 0.871 | -6.5% |
| NFL | B_dog_cushion | 85_90 | br_veto20 | 4 | 2 | 2 | 1.000 | 0.870 | 0.900 | +13.6% | 13.22 | 0.328 | 2 | 1.000 | +14.6% |
| NFL | B_dog_cushion | 85_90 | br_veto30 | 19 | 9 | 4 | 1.000 | 0.873 | 0.870 | +13.4% | 97.34 | 6.45e-05 | 15 | 1.000 | +13.5% |
| NFL | B_dog_cushion | 90_95 | br_veto20 | 4 | 2 | 2 | 1.000 | 0.920 | 0.940 | +7.7% | 13.07 | 0.328 | 2 | 1.000 | +8.2% |
| NFL | B_dog_cushion | 90_95 | br_veto30 | 9 | 7 | 4 | 1.000 | 0.919 | 0.930 | +7.8% | 22.13 | 0.00436 | 6 | 1.000 | +7.6% |
| NHL | A_fav_alt | 85_90 | br_veto30 | 7 | 7 | 6 | 1.000 | 0.853 | 0.815 | +15.3% | 456.88 | 1.03e-10 | 1 | 1.000 | +15.3% |

**Read:** The veto helps only on tiny NFL all-hit subsets (n=4-19, q significant because zero failures) and hurts the larger NBA cushion samples (NBA 85-90c baseline -1.8% -> veto30 -3.4%; NBA 90-95c baseline -5.9% -> veto30 -8.6%). It is not a reliable improvement.

### 4.4 Proxy calibration across past seasons (NOT a ROI claim)

PROXY ONLY: `consensus_games` closing lines and `team_games` outcomes across 2024-25, 2025-26 and 2026-27 (6,536 games). No Kalshi asks and no fee-adjusted ROI claim.

| sport | season | games | fav win | fav -1.5 | fav +1.5 | dog exact cushion | Brier fav win |
|---|---|---|---|---|---|---|---|
| NBA | 2024-25 | 1111 | 0.699 | 0.674 | 0.721 | 0.665 | 0.199 |
| NBA | 2025-26 | 1231 | 0.695 | 0.673 | 0.711 | 0.650 | 0.196 |
| NBA | 2026-27 | 466 | 0.659 | 0.639 | 0.680 | 0.734 | 0.213 |
| NFL | 2024-25 | 153 | 0.739 | 0.706 | 0.758 | 0.699 | 0.194 |
| NFL | 2025-26 | 278 | 0.662 | 0.637 | 0.698 | 0.691 | 0.223 |
| NFL | 2026-27 | 228 | 0.667 | 0.649 | 0.693 | 0.715 | 0.215 |
| NHL | 2024-25 | 1146 | 0.579 | 0.393 | 0.782 | 0.739 | 0.244 |
| NHL | 2025-26 | 1312 | 0.512 | 0.330 | 0.762 | 0.768 | 0.251 |
| NHL | 2026-27 | 611 | 0.579 | 0.376 | 0.800 | 0.738 | 0.239 |

Synthetic probability-band hit rates (model probability bands, no prices):

| sport | arm | model p band | n | mean model p | actual hit |
|---|---|---|---|---|---|
| NBA | fav_ml | 85_90 | 219 | 0.873 | 0.881 |
| NBA | fav_ml | 90_95 | 67 | 0.918 | 0.955 |
| NBA | fav_minus_1.5 | 85_90 | 138 | 0.871 | 0.899 |
| NBA | fav_minus_1.5 | 90_95 | 34 | 0.921 | 0.941 |
| NBA | fav_plus_1.5 | 85_90 | 292 | 0.874 | 0.870 |
| NBA | fav_plus_1.5 | 90_95 | 135 | 0.920 | 0.941 |
| NBA | dog_exact_cushion | 85_90 | 45 | 0.868 | 0.800 |
| NBA | dog_exact_cushion | 90_95 | 10 | 0.921 | 0.800 |
| NFL | fav_ml | 85_90 | 44 | 0.874 | 0.841 |
| NFL | fav_ml | 90_95 | 29 | 0.918 | 0.897 |
| NFL | fav_minus_1.5 | 85_90 | 37 | 0.877 | 0.973 |
| NFL | fav_minus_1.5 | 90_95 | 14 | 0.916 | 0.786 |
| NFL | fav_plus_1.5 | 85_90 | 57 | 0.875 | 0.772 |
| NFL | fav_plus_1.5 | 90_95 | 44 | 0.922 | 0.932 |
| NFL | dog_exact_cushion | 85_90 | 24 | 0.868 | 0.875 |
| NFL | dog_exact_cushion | 90_95 | 2 | 0.921 | 0.500 |
| NHL | fav_ml | 90_95 | 1 | 0.933 | 0.000 |
| NHL | fav_plus_1.5 | 85_90 | 132 | 0.865 | 0.856 |
| NHL | fav_plus_1.5 | 90_95 | 7 | 0.920 | 0.429 |
| NHL | dog_exact_cushion | 85_90 | 46 | 0.866 | 0.913 |
| NHL | dog_exact_cushion | 90_95 | 4 | 0.923 | 0.750 |

## 5. Multiple-testing correction and ledger

- **Variants logged:** 108 total attempts (56 non-empty). p-values from date-clustered t-stats (df = n_date_clusters - 1); BH q-values across all logged variants.
- **BH q<=0.05:** 7 variants, all tiny all-hit (n<50). **Certified positives (n>=50, >=5 date clusters, positive full and test ROI, q<=0.05): 0.**
- All variants were appended to the append-only `research/freebuff_runs/experiment_log.jsonl` under study `W1-D27-DOMINANT` via `frozen_evaluator.append_log`; the study CSV copy is `research/freebuff_runs/w1_d27_dominant_work/w1_d27_dominant_multiple_testing_ledger.csv`.

| variant | n | games | dates | hit | ask | fee ROI | t_date | BH q | test n | test ROI | gate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NHL__A_fav_alt__85_90__br_veto30 | 7 | 7 | 6 | 1.000 | 0.853 | +15.3% | 456.88 | 1.03e-10 | 1 | +15.3% | reject (<50 n or all-hit small clusters) |
| ALL__A_ml__90_95__all | 13 | 13 | 12 | 1.000 | 0.913 | +8.5% | 19.98 | 2.92e-08 | 1 | +6.5% | reject (<50 n or all-hit small clusters) |
| NBA__A_ml__90_95__all | 9 | 9 | 9 | 1.000 | 0.909 | +9.0% | 17.88 | 3.53e-06 | 0 | - | reject (<50 n or all-hit small clusters) |
| NFL__B_dog_cushion__85_90__br_veto30 | 19 | 9 | 4 | 1.000 | 0.873 | +13.4% | 97.34 | 6.45e-05 | 15 | +13.5% | reject (<50 n or all-hit small clusters) |
| NFL__B_dog_cushion__90_95__br_veto30 | 9 | 7 | 4 | 1.000 | 0.919 | +7.8% | 22.13 | 0.00436 | 6 | +7.6% | reject (<50 n or all-hit small clusters) |
| NFL__A_ml__90_95__all | 4 | 4 | 3 | 1.000 | 0.922 | +7.3% | 22.12 | 0.0314 | 1 | +6.5% | reject (<50 n or all-hit small clusters) |
| NFL__B_dog_cushion__90_95__edge2c | 6 | 4 | 3 | 1.000 | 0.920 | +7.6% | 22.43 | 0.0314 | 4 | +7.9% | reject (<50 n or all-hit small clusters) |

## 6. Cross-game tickets after empirical RFQ haircut

Pools use real Kalshi asks; one leg per game; ticket ask = product of leg asks; fee = ceil(7*prod_ask*(1-prod_ask)*100)/100; ticket wins only if all legs hit. Haircut tables: primary (earlier matchup/FBQ836): k=3 10% (estimate), k=5 14.32% (FBQ836 5-8 mean), k=8 32.24% (FBQ836 5-8 median), k=12 18.73% (FBQ836 9-12 mean); sensitivity win85: k=5 20%, k=12 17.27%. Tickets sampled B=400 per pool/k; test split used when it has >=12 distinct games, else full sample.

**NBA__B_dog_cushion__85_90__all** (legs=186, games=117, dates=18, split=test)

| legs | n tickets | dates elig | avg prod ask | ticket hit | ROI no haircut | ROI primary haircut | ROI win85 haircut | t haircut |
|---|---|---|---|---|---|---|---|---|
| 3 | 400 | 9 | 0.657 | 0.715 | +5.6% | -5.0% | -5.0% | -0.37 |
| 5 | 400 | 7 | 0.497 | 0.438 | -15.4% | -27.5% | -32.3% | -1.06 |
| 8 | 400 | 5 | 0.329 | 0.312 | -10.5% | -39.4% | -39.4% | -1.01 |
| 12 | 400 | 3 | 0.188 | 0.000 | -100.0% | -100.0% | -100.0% | - |

**NBA__B_dog_cushion__90_95__all** (legs=261, games=117, dates=18, split=test)

| legs | n tickets | dates elig | avg prod ask | ticket hit | ROI no haircut | ROI primary haircut | ROI win85 haircut | t haircut |
|---|---|---|---|---|---|---|---|---|
| 3 | 400 | 9 | 0.784 | 0.700 | -12.9% | -21.7% | -21.7% | -1.95 |
| 5 | 400 | 7 | 0.665 | 0.490 | -28.5% | -38.7% | -42.8% | -1.99 |
| 8 | 400 | 5 | 0.523 | 0.330 | -39.2% | -58.8% | -58.8% | -2.65 |
| 12 | 400 | 3 | 0.380 | 0.005 | -98.7% | -99.0% | -99.0% | -201.79 |

**NFL__B_dog_cushion__85_90__all** (legs=46, games=31, dates=8, split=test)

| legs | n tickets | dates elig | avg prod ask | ticket hit | ROI no haircut | ROI primary haircut | ROI win85 haircut | t haircut |
|---|---|---|---|---|---|---|---|---|
| 3 | 400 | 2 | 0.656 | 0.885 | +31.0% | +17.9% | +17.9% | 1.09 |
| 5 | 400 | 1 | 0.500 | 0.605 | +16.3% | -0.4% | -7.0% | - |
| 8 | 400 | 1 | 0.330 | 0.398 | +13.4% | -23.2% | -23.2% | - |
| 12 | 400 | 1 | 0.190 | 0.075 | -64.3% | -71.0% | -70.5% | - |

**NFL__B_dog_cushion__90_95__all** (legs=34, games=27, dates=10, split=test)

| legs | n tickets | dates elig | avg prod ask | ticket hit | ROI no haircut | ROI primary haircut | ROI win85 haircut | t haircut |
|---|---|---|---|---|---|---|---|---|
| 3 | 400 | 2 | 0.773 | 0.850 | +7.2% | -3.5% | -3.5% | -0.19 |
| 5 | 400 | 1 | 0.666 | 0.465 | -32.3% | -42.0% | -45.8% | - |
| 8 | 400 | 1 | 0.522 | 0.100 | -81.6% | -87.5% | -87.5% | - |
| 12 | 0 | 0 | - | - | - | - | - | - |

**NHL__A_fav_alt__85_90__all** (legs=36, games=36, dates=29, split=full)

| legs | n tickets | dates elig | avg prod ask | ticket hit | ROI no haircut | ROI primary haircut | ROI win85 haircut | t haircut |
|---|---|---|---|---|---|---|---|---|
| 3 | 400 | 1 | 0.629 | 1.000 | +54.2% | +38.7% | +38.7% | - |
| 5 | 0 | 0 | - | - | - | - | - | - |
| 8 | 0 | 0 | - | - | - | - | - | - |
| 12 | 0 | 0 | - | - | - | - | - | - |

**ALL__A_fav_alt__85_90__all** (legs=48, games=44, dates=31, split=test)

| legs | n tickets | dates elig | avg prod ask | ticket hit | ROI no haircut | ROI primary haircut | ROI win85 haircut | t haircut |
|---|---|---|---|---|---|---|---|---|
| 3 | 400 | 3 | 0.647 | 0.315 | -52.8% | -57.5% | -57.5% | -1.32 |
| 5 | 400 | 1 | 0.486 | 1.000 | +97.8% | +69.4% | +58.2% | - |
| 8 | 0 | 0 | - | - | - | - | - | - |
| 12 | 0 | 0 | - | - | - | - | - | - |

**ALL__B_dog_cushion__85_90__all** (legs=232, games=148, dates=19, split=test)

| legs | n tickets | dates elig | avg prod ask | ticket hit | ROI no haircut | ROI primary haircut | ROI win85 haircut | t haircut |
|---|---|---|---|---|---|---|---|---|
| 3 | 400 | 9 | 0.657 | 0.730 | +7.9% | -2.9% | -2.9% | -0.26 |
| 5 | 400 | 7 | 0.495 | 0.512 | -0.4% | -14.7% | -20.3% | -0.78 |
| 8 | 400 | 7 | 0.325 | 0.260 | -24.7% | -49.0% | -49.0% | -1.91 |
| 12 | 400 | 4 | 0.189 | 0.083 | -60.4% | -67.8% | -67.3% | -2.09 |

**ALL__B_dog_cushion__90_95__all** (legs=295, games=144, dates=19, split=test)

| legs | n tickets | dates elig | avg prod ask | ticket hit | ROI no haircut | ROI primary haircut | ROI win85 haircut | t haircut |
|---|---|---|---|---|---|---|---|---|
| 3 | 400 | 9 | 0.783 | 0.787 | -1.9% | -11.7% | -11.7% | -1.48 |
| 5 | 400 | 7 | 0.662 | 0.507 | -25.6% | -36.3% | -40.5% | -2.95 |
| 8 | 400 | 7 | 0.520 | 0.307 | -43.0% | -61.4% | -61.4% | -3.48 |
| 12 | 400 | 4 | 0.379 | 0.087 | -78.1% | -82.2% | -81.9% | -5.58 |

**Read:** All multi-leg pools with more than one eligible date lose after the RFQ haircut at k>=3; the few positive-looking cells come from one or two eligible dates (NFL only 1-2 test dates with enough games; NHL favorite alt 85-90c only one date with 3 games), so they have no date-cluster inference. Adding legs past k=3 multiplies a loss-making leg pool and adds haircut, making ROI worse. No ticket pool is deployable.

## 7. Artifacts and cleanup

- Scripts: `w1_d27_dominant_build_hist_quotes.py`, `w1_d27_dominant_prep_quotes.py`, `w1_d27_dominant_eval_agent37.py` (Agent37), `w1_d27_dominant_finalize.py`.
- Compact outputs: `research/freebuff_runs/w1_d27_dominant_results.json`, `research/freebuff_runs/w1_d27_dominant_work/w1_d27_dominant_multiple_testing_ledger.csv`, `research/freebuff_runs/w1_d27_dominant_work/agent37_out/000/output/agent37_results.json`.
- This report is mirrored identically at `research/freebuff_runs/outputs/w1_d27_dominant_report.md`.
- Intermediate raw quote/leg parquet dumps are deleted after evaluation; no raw prediction dumps remain.

## 8. Limitations and next step

- NBA and NFL alt-spread history is only Dec 3-26 (20 dates of quote_time_log, 18 dates for NBA spreads, 8-10 date clusters for NFL cushions); pre-December real Kalshi data adds ML legs and NHL puck-line legs only.
- Dominant-side ML at 85-95c is sparse (NBA n=24/9, NFL n=8/4, NHL n=0/0 at 85-90c/90-95c). Any rule built only on these legs cannot be certified from this sample.
- Kalshi candlestick quotes are last valid pregame marks; execution size/liquidity is not modeled beyond the posted ask. No maker fills or queue position are claimed.
- Next step: forward shadow only (no capital) on dates after 2026-12-26 for the predeclared large-n negative/positive baselines, and collect additional real Kalshi NBA/NFL alt-spread candles in 2027 to reach >=50 games / >=10 date clusters per sport-band before proposing any paper test.
