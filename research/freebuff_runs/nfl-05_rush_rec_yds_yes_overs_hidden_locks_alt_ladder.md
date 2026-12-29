# 01_NFL-05: NFL rushing & receiving yards YES overs — main-line hidden locks + R-1/R-2 alt ladder

Generated: 2026-12-25T02:24:35.163434+00:00 (UTC). Research only. Zero live wiring; CoS-028 remains in force.
All SQLite access was read-only (`file:...?mode=ro`). No bets, orders, or external sends. Taker at the ask only; no maker-ROI claim is made.

## Bottom line
- **Verdict: NO EDGE.** Passed cells: none.
- F3-graded is real Kalshi YES asks from `master.db` `quotes` (read-only, indexed by event) for the settled 2026 games in weeks 8-15. F3-forward is the Dec-23/24/25 2026 `kalshi_ladder_snapshot` (week 16); those games were not final at run time, so it is ungraded and is not used to certify.

## 1. Data, fixed split, and guardrail coverage
- Features: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet` (01_NFL-01); the 8 same-game leak columns are absent. Model features: 81 strictly lagged lag/context/physicality columns; no same-game wopr/target_share/air_yards_share/snap_pct/offense_snaps/receiving_air_yards/route_proxy.
- Book-line rows loaded 2023-2025 (rush + rec): 31250; dropped for vig proxy `ask - fair > 0.05` or invalid: 380. Real-vig ask = 1/over_decimal; fair = devig market_p; exact ceil taker fee applied.
- Folds: F1 train 2023 -> test 2024; F2 train 2023-2024 -> test 2025; F3 train 2023-2025 -> test 2026 real Kalshi asks.
- F3-graded coverage: 91 settled games with quotes out of 117 scheduled in weeks 8-15, 24 ET slate dates, 1671 player-games ({'player_rush_yds': 537, 'player_reception_yds': 1134}); rows excluded: not-pregame 698, spread>0.05 987, unmatched player 47, DNP/unknown 11. Weeks 8-15 only; week-16 quotes are excluded as unsettled.
- F3-forward snapshot coverage: raw rows 54022 across 3 UTC fetch dates (2 ET dates), 16 games, 5 ET slate dates (2026-12-24..2026-12-28); pregame filter excluded 0, missing price 0, spread>0.05 996, unmatched ticker 0; final rung rows 501 (241 player-games). All forward rows are ungraded.
- `research/model_continuous/quote_time_log` has no NFL prop series; `research/forward_tracker/results.jsonl` has 0 settled KXNFL rows. `data/real_kalshi_combos.jsonl` was not used. No date padding.
- 2026 lag-state builder reproducibility: recomputed lag features matched the 01_NFL-01 clean table 2026 week-16 values exactly on matched players (max abs diff 0.0 on targets/carries/snap/receiving/rushing/adot/wopr/target_share lags).

## 2. Pre-registered cells and definitions (12 cells)
- Cells: market {rush, rec} x rung {main, R1, R2} x guards {unguarded, guarded}.
- Conviction: model `p_model >= ask + exact ceil taker fee` on the player-game's main line inside ask band 0.35-0.65. Main-line cell universe = main-line YES with 0.35 <= ask <= 0.65. R1/R2 cells are selected by that same main-line conviction; the same-rung unfiltered base is all R1/R2 rows.
- Guards (thresholds chosen on training folds only): rush = RB prior-3 snap share >= floor and abs spread < max; rec = lagged targets/game prior-3 >= floor and abs spread < max.
  - F1_rec: floor=3.0, spread_max=10.0 (train dud50=0.251, train n=1493)
  - F1_rush: floor=0.45, spread_max=10.0 (train dud50=0.266, train n=699)
  - F2_rec: floor=3.0, spread_max=10.0 (train dud50=0.256, train n=3153)
  - F2_rush: floor=0.4, spread_max=7.0 (train dud50=0.272, train n=1281)
  - F3_rec: floor=3.0, spread_max=10.0 (train dud50=0.265, train n=4771)
  - F3_rush: floor=0.4, spread_max=7.0 (train dud50=0.273, train n=1945)
- Dud definition: selected leg actual yards <= 0.5 * line (dud50); zero-rate = actual == 0. DNP excluded.
- Gate: B=2000 game-clustered bootstrap CIs; BH and Holm across the 12 F3-graded cells. HIDDEN LOCK requires n>=50, hit rate > mean(ask+fee), ROI cluster 95% CI > 0, Holm<0.05, and positive F1/F2 book ROI; ALT LADDER requires n>=50, ROI cluster 95% CI > 0, Holm<0.05, and selected hit rate > same-rung unfiltered base.

## 3. F3-graded results (2026 real Kalshi YES asks, weeks 8-15)
| cell | n | hit | mean ask+fee | ROI post-fee | ROI 95% CI (gid) | p(ROI<=0) | Holm | BH | dud50 | zero | F1 ROI | F2 ROI | gate |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| rush|main|unguarded | 110 | 0.409 | 0.454 | -9.39% | [-27.33%, +9.12%] | 0.847 | 1.000 | 0.954 | 0.427 | 0.118 | -19.32% | -14.08% | fail |
| rush|main|guarded | 40 | 0.350 | 0.458 | -23.06% | [-50.19%, +3.72%] | 0.954 | 1.000 | 0.954 | 0.450 | 0.075 | -30.97% | +7.93% | fail |
| rush|R1|unguarded | 54 | 0.519 | 0.610 | -15.47% | [-34.57%, +6.24%] | 0.921 | 1.000 | 0.954 | 0.259 | 0.074 | +22.12% | -100.00% | fail |
| rush|R1|guarded | 24 | 0.458 | 0.608 | -25.35% | [-52.92%, +3.89%] | 0.953 | 1.000 | 0.954 | 0.292 | 0.042 | +14.37% | n/a | fail |
| rush|R2|unguarded | 31 | 0.581 | 0.718 | -18.91% | [-42.25%, +6.07%] | 0.939 | 1.000 | 0.954 | 0.129 | 0.065 | -56.26% | n/a | fail |
| rush|R2|guarded | 14 | 0.571 | 0.725 | -21.24% | [-47.09%, +12.70%] | 0.902 | 1.000 | 0.954 | 0.143 | 0.071 | -100.00% | n/a | fail |
| rec|main|unguarded | 372 | 0.487 | 0.479 | +1.71% | [-8.61%, +12.59%] | 0.377 | 1.000 | 0.954 | 0.347 | 0.231 | -13.30% | -4.32% | fail |
| rec|main|guarded | 170 | 0.500 | 0.488 | +2.15% | [-15.53%, +19.57%] | 0.416 | 1.000 | 0.954 | 0.318 | 0.212 | -9.78% | -8.55% | fail |
| rec|R1|unguarded | 193 | 0.601 | 0.599 | +0.21% | [-10.70%, +10.87%] | 0.485 | 1.000 | 0.954 | 0.264 | 0.155 | -6.33% | -2.90% | fail |
| rec|R1|guarded | 128 | 0.602 | 0.598 | +0.24% | [-15.19%, +15.68%] | 0.480 | 1.000 | 0.954 | 0.258 | 0.164 | -6.75% | -13.16% | fail |
| rec|R2|unguarded | 133 | 0.692 | 0.686 | +0.87% | [-10.35%, +11.46%] | 0.434 | 1.000 | 0.954 | 0.211 | 0.135 | +0.41% | -8.92% | fail |
| rec|R2|guarded | 97 | 0.691 | 0.686 | +0.36% | [-12.62%, +13.44%] | 0.474 | 1.000 | 0.954 | 0.216 | 0.144 | -1.24% | -27.31% | fail |

## 4. Alt ladder: selected vs same-rung unfiltered base (F3-graded)
| cell | n sel | hit sel | hit base | delta hit (gid 95% CI) | base ROI | sel ROI |
|---|---:|---:|---:|---|---:|---:|
| rush|R1|unguarded | 54 | 0.519 | 0.571 | -0.053 [-0.169, 0.071] | -10.45% | -15.47% |
| rush|R1|guarded | 24 | 0.458 | 0.571 | -0.113 [-0.275, 0.066] | -10.45% | -25.35% |
| rush|R2|unguarded | 31 | 0.581 | 0.689 | -0.108 [-0.266, 0.062] | -6.75% | -18.91% |
| rush|R2|guarded | 14 | 0.571 | 0.689 | -0.117 [-0.306, 0.125] | -6.75% | -21.24% |
| rec|R1|unguarded | 193 | 0.601 | 0.585 | 0.016 [-0.040, 0.074] | -6.15% | +0.21% |
| rec|R1|guarded | 128 | 0.602 | 0.585 | 0.017 [-0.064, 0.096] | -6.15% | +0.24% |
| rec|R2|unguarded | 133 | 0.692 | 0.669 | 0.023 [-0.046, 0.089] | -5.88% | +0.87% |
| rec|R2|guarded | 97 | 0.691 | 0.669 | 0.022 [-0.060, 0.102] | -5.88% | +0.36% |

## 5. F1/F2 book-line consistency (same cells)
| cell | F1 n | F1 hit | F1 ROI | F1 p | F2 n | F2 hit | F2 ROI | F2 p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rec|R1|guarded | 117 | 0.521 | -6.75% | 0.767 | 70 | 0.486 | -13.16% | 0.890 |
| rec|R1|unguarded | 206 | 0.524 | -6.33% | 0.842 | 123 | 0.545 | -2.90% | 0.648 |
| rec|R2|guarded | 25 | 0.560 | -1.24% | 0.552 | 22 | 0.409 | -27.31% | 0.901 |
| rec|R2|unguarded | 37 | 0.568 | +0.41% | 0.511 | 37 | 0.514 | -8.92% | 0.728 |
| rec|main|guarded | 230 | 0.500 | -9.78% | 0.947 | 162 | 0.500 | -8.55% | 0.874 |
| rec|main|unguarded | 464 | 0.481 | -13.30% | 1.000 | 381 | 0.525 | -4.32% | 0.826 |
| rush|R1|guarded | 16 | 0.625 | +14.37% | 0.302 | 0 | n/a | n/a | n/a |
| rush|R1|unguarded | 21 | 0.667 | +22.12% | 0.147 | 2 | 0.000 | -100.00% | 1.000 |
| rush|R2|guarded | 3 | 0.000 | -100.00% | 1.000 | 0 | n/a | n/a | n/a |
| rush|R2|unguarded | 4 | 0.250 | -56.26% | 0.946 | 0 | n/a | n/a | n/a |
| rush|main|guarded | 66 | 0.364 | -30.97% | 0.994 | 27 | 0.519 | +7.93% | 0.313 |
| rush|main|unguarded | 83 | 0.422 | -19.32% | 0.954 | 43 | 0.419 | -14.08% | 0.830 |

## 6. F3-forward Dec-23/24/25 week-16 snapshot selections (ungraded)
- rec: 323 rung rows, 159 player-games across 16 games and 5 ET dates (2026-12-24..2026-12-28); main-line band 142, convicted player-games 53.
- rush: 178 rung rows, 82 player-games across 16 games and 5 ET dates (2026-12-24..2026-12-28); main-line band 74, convicted player-games 12.
| cell | n universe | n selected | games selected |
|---|---:|---:|---:|
| rec|R1|guarded | 94 | 23 | 11 |
| rec|R1|unguarded | 94 | 29 | 11 |
| rec|R2|guarded | 70 | 22 | 11 |
| rec|R2|unguarded | 70 | 24 | 11 |
| rec|main|guarded | 142 | 27 | 12 |
| rec|main|unguarded | 142 | 53 | 12 |
| rush|R1|guarded | 55 | 2 | 2 |
| rush|R1|unguarded | 55 | 6 | 5 |
| rush|R2|guarded | 41 | 2 | 2 |
| rush|R2|unguarded | 41 | 6 | 5 |
| rush|main|guarded | 74 | 5 | 4 |
| rush|main|unguarded | 74 | 12 | 9 |

## 7. Dud rate with and without guards (F3-graded)
| market/rung | unguarded dud50 | guarded dud50 | unguarded zero | guarded zero |
|---|---:|---:|---:|---:|
| rush/main | 0.427 | 0.450 | 0.118 | 0.075 |
| rush/R1 | 0.259 | 0.292 | 0.074 | 0.042 |
| rush/R2 | 0.129 | 0.143 | 0.065 | 0.071 |
| rec/main | 0.347 | 0.318 | 0.231 | 0.212 |
| rec/R1 | 0.264 | 0.258 | 0.155 | 0.164 |
| rec/R2 | 0.211 | 0.216 | 0.135 | 0.144 |

## 8. Why it missed
- Best F3-graded main-line ROI among cells with n>=50: +2.15%. Best F3-graded alt ROI among cells with n>=50: +0.87%.
- Cells with n>=50: 8/12; cells with game-clustered ROI CI lower bound > 0: 0/12.
- Pooled graded OOS (all folds/cells): Brier model 0.251 vs market 0.248; overall post-fee ROI -10.22%. The strictly lagged model is close to but not better than the market, so requiring `p_model >= ask + fee` selects thin-edge subsets whose realized hit rate does not clear the ask plus taker fee after game-clustered uncertainty.
- On Kalshi real asks the ask already embeds the kalshi fee-layer vig (over ask + under ask - 1 ~ 1-2c) plus the exact ceil taker fee (~2c at 0.50). The model's ~1-3c calibration noise is not enough to beat both.

## 9. Next hypothesis
- Test whether the softened main-line market is only exploitable with within-week information not in these lagged features (e.g., injury/role news, weather, or opponent coverage), which must be strictly timestamped before kickoff.
- Re-test the alt-ladder translation when the Dec-24..28 week-16 snapshot settles; add the graded week-16 rows and check whether main-line conviction survives into R-1/R-2 after fees.
- Do not attempt maker-ROI claims for NFL props without a fill-conditional maker simulation; FBQ-404 `shadow_sim.parquet` currently has no NFL rows.

## 10. Artifacts and compliance
- Script: `research/freebuff_runs/nfl-05_rush_rec_yds_yes_overs_hidden_locks_alt_ladder.py`
- Metrics JSON: `research/freebuff_runs/nfl-05_rush_rec_yds_yes_overs_hidden_locks_alt_ladder.json`
- Report: `research/freebuff_runs/nfl-05_rush_rec_yds_yes_overs_hidden_locks_alt_ladder.md`
- Blind recompute on graded OOS rows: PROMOTE_OK (split {'status': 'CLEAN', 'checks': ['dates parseable (2024-09-05 .. 2026-12-21)']}); blocks=[].
- OOS prediction parquet was produced, blind-recomputed, then deleted per disk hygiene (verdict NO EDGE, not a certified EDGE winner).
- CoS-064 Guardrail 1: no synthetic `translated_main_fair` rows; real-vig book asks and real Kalshi asks only; exact ceil taker fees; DNP excluded; spread/vig proxy capped at 0.05.
- CoS-064 Guardrail 2: ET game dates used; full multi-date graded 2026 F3 (24 ET dates, 91 games) plus separate ungraded Dec-23/24 snapshot (3 UTC fetch dates, 2 ET dates); actual counts and exclusions reported above; results.jsonl has 0 settled KXNFL rows and quote_time_log has no NFL props.
- CoS-064 Guardrail 3: no maker-ROI claim; default evaluation is taker at the ask. No live wiring; no tracked source edits.
