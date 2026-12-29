# FBQ-490: NFL Alt-Spread & Alt-Total Discrete Key-Number PMF (3/6/7/10/14) Conditioned on Dome vs Wind/Temp & Pace-of-Play

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; zero live wiring; zero bets; no API/secrets; no SQLite writes.

## 1. Data & Fixed Walk-Forward Split
- Historical closing lines/scores/weather: `data/raw/nfl_games.csv` REG 2023-2026, n=1,088 games, scored=1,040. Seasons: {'2023-24': 272, '2024-25': 272, '2025-26': 272, '2026-27': 272}.
- Causal pre-tip pace features: `data/raw/nfl_week_*.csv` team-game plays/pass-rate/2-pt conversions, strictly prior date rolling <=10 games. pace_spp non-null=976, pass_rate non-null=976, two_pt_lg non-null=1,036.
- Regime counts (all REG 2023-2026): {'calm': 557, 'dome': 342, 'bad': 189}. Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 full Dec-2026 real Kalshi asks. Zero gid overlap; Nov 28-29 excluded.

## 2. Discrete Key-Number PMF & Regime Diagnostics
Base PMF = training empirical integer-outcome residual histogram relative to the closing line (preserves exact discrete key-number spikes). Regime histograms are empirical dome / outdoor-calm / outdoor-wind-or-cold residuals shrunk to the pooled histogram (K=150); LOC and SCALE use strong-ridge (alpha=25 loc, alpha=60 variance) location/fractional-scale tilts on weather + pace features. B1_market_close = closing line location + unconditional empirical discrete residual PMF (fit on train fold only).

### Exact key-number mass by regime (REG 2023-2025, training seasons)
| regime | n | mean_total | sd_total | P|m|=3 | P|m|=6 | P|m|=7 | P|m|=10 | P|m|=14 | P(key totals) |
|---|---|---|---|---|---|---|---|---|---|
| dome | 267 | 46.70 | 13.50 | 0.1199 | 0.0637 | 0.1049 | 0.0375 | 0.0412 | 0.2996 |
| calm | 372 | 45.34 | 13.78 | 0.1667 | 0.0672 | 0.0645 | 0.0511 | 0.0430 | 0.2930 |
| bad | 177 | 42.30 | 12.85 | 0.1243 | 0.0678 | 0.0904 | 0.0282 | 0.0508 | 0.2881 |

Top totals: 43 (4.3%), 51 (4.3%), 41 (4.0%), 37 (4.0%), 44 (3.6%), 47 (3.4%), 48 (3.3%), 46 (2.9%).

### Ridge location/scale coefficients (final fit on 2023-2025)
| market | feature | loc_coef | var_coef |
|---|---|---|---|
| total | dome | 0.1205 | 2.2386 |
| total | bad_weather | -0.5072 | -13.0616 |
| total | wind10 | -0.6993 | -5.3046 |
| total | cold_le32 | 0.5459 | 2.0178 |
| total | roof_open | 1.1815 | 8.7643 |
| total | weather_missing | -0.6305 | -0.2754 |
| total | pace_spp | 0.1035 | -1.2174 |
| total | pass_rate | -0.0534 | 3.3164 |
| total | pass_mismatch | 0.3700 | 1.2948 |
| margin | dome | -0.1520 | -11.5240 |
| margin | bad_weather | -0.1313 | -15.8779 |
| margin | wind10 | -0.0712 | 10.0263 |
| margin | cold_le32 | 1.3291 | 57.0708 |
| margin | roof_open | -0.1819 | -6.4446 |
| margin | weather_missing | -0.4294 | -20.3393 |
| margin | pace_spp | -0.5928 | -7.9917 |
| margin | pass_rate | -0.7280 | -3.7649 |
| margin | pass_mismatch | -0.7521 | 9.9146 |

## 3. F1/F2 OOS Scoring vs B1_market_close (clustered 95% CI, BH q)
- Hist formal tests=300 total; BH<=0.05=0, Holm<=0.05=0.
- Hist pass F1=False F2=False matched=False cells=0.
| fold | market | variant | n_alt_legs | brier | brier_B1 | delta_brier | delta_logloss |
|---|---|---|---|---|---|---|---|
| F1 | total | REGIME | 6528 | 0.19914 | 0.19945 | -0.00032 | -0.00074 |
| F1 | total | LOC | 6528 | 0.20474 | 0.19945 | 0.00529 | 0.01410 |
| F1 | total | SCALE | 6528 | 0.20629 | 0.19945 | 0.00684 | 0.02141 |
| F1 | total | FULL | 6528 | 0.20618 | 0.19945 | 0.00673 | 0.01896 |
| F1 | total | T2735U_CREATIVE | 6528 | 0.20624 | 0.19945 | 0.00679 | 0.02215 |
| F1 | total | FULL_CREATIVE | 6528 | 0.20713 | 0.19945 | 0.00767 | 0.02454 |
| F1 | spread | REGIME | 7478 | 0.24155 | 0.24121 | 0.00035 | 0.00190 |
| F1 | spread | LOC | 7478 | 0.25495 | 0.24121 | 0.01375 | 0.04208 |
| F1 | spread | SCALE | 7478 | 0.24205 | 0.24121 | 0.00085 | 0.00392 |
| F1 | spread | FULL | 7478 | 0.25575 | 0.24121 | 0.01454 | 0.05010 |
| F1 | spread | T2735U_CREATIVE | 7478 | 0.24301 | 0.24121 | 0.00181 | 0.00957 |
| F1 | spread | FULL_CREATIVE | 7478 | 0.24318 | 0.24121 | 0.00197 | 0.01117 |
| F2 | total | REGIME | 6528 | 0.20820 | 0.20796 | 0.00024 | 0.00070 |
| F2 | total | LOC | 6528 | 0.20671 | 0.20796 | -0.00125 | -0.00297 |
| F2 | total | SCALE | 6528 | 0.20880 | 0.20796 | 0.00084 | 0.00306 |
| F2 | total | FULL | 6528 | 0.20659 | 0.20796 | -0.00138 | -0.00268 |
| F2 | total | T2735U_CREATIVE | 6528 | 0.20958 | 0.20796 | 0.00161 | 0.00541 |
| F2 | total | FULL_CREATIVE | 6528 | 0.21000 | 0.20796 | 0.00203 | 0.00695 |
| F2 | spread | REGIME | 7413 | 0.24944 | 0.24914 | 0.00030 | 0.00129 |
| F2 | spread | LOC | 7413 | 0.25421 | 0.24914 | 0.00507 | 0.01871 |
| F2 | spread | SCALE | 7413 | 0.25693 | 0.24914 | 0.00779 | 0.02862 |
| F2 | spread | FULL | 7413 | 0.25431 | 0.24914 | 0.00517 | 0.02037 |
| F2 | spread | T2735U_CREATIVE | 7413 | 0.25610 | 0.24914 | 0.00696 | 0.02564 |
| F2 | spread | FULL_CREATIVE | 7413 | 0.25643 | 0.24914 | 0.00729 | 0.02746 |

### BH<=0.10 hist cells (improvement = delta<0)
| id | n | delta | CI | p | q_BH |
|---|---|---|---|---|---|
| HIST|LOC|total|F1|logloss|band75_90|gid | 1088 | 0.03020 | [0.00851,0.05388] | 0.0040 | 0.0750 |
| HIST|FULL|total|F1|logloss|all_alt|date | 6528 | 0.01896 | [0.00565,0.03170] | 0.0040 | 0.0750 |
| HIST|FULL|total|F1|logloss|band75_90|gid | 1088 | 0.03543 | [0.01004,0.06232] | 0.0030 | 0.0750 |
| HIST|LOC|spread|F1|brier|band35_70|gid | 2708 | 0.02784 | [0.01077,0.04495] | 0.0020 | 0.0750 |
| HIST|LOC|spread|F1|logloss|all_alt|gid | 7478 | 0.04208 | [0.01365,0.07305] | 0.0040 | 0.0750 |
| HIST|LOC|spread|F1|logloss|band35_70|gid | 2708 | 0.06405 | [0.02506,0.10144] | 0.0020 | 0.0750 |
| HIST|FULL|spread|F1|brier|band35_70|gid | 2708 | 0.02816 | [0.01136,0.04494] | 0.0020 | 0.0750 |
| HIST|FULL|spread|F1|logloss|all_alt|gid | 7478 | 0.05010 | [0.01762,0.08291] | 0.0040 | 0.0750 |
| HIST|FULL|spread|F1|logloss|all_alt|date | 7478 | 0.05010 | [0.01966,0.08076] | 0.0010 | 0.0750 |
| HIST|FULL|spread|F1|logloss|band35_70|gid | 2708 | 0.06532 | [0.02989,0.10354] | 0.0010 | 0.0750 |
| HIST|SCALE|spread|F2|brier|band75_90|gid | 20 | 0.12467 | [0.05346,0.18255] | 0.0040 | 0.0750 |
| HIST|SCALE|spread|F2|logloss|band75_90|gid | 20 | 0.51604 | [0.19378,0.81548] | 0.0040 | 0.0750 |
| HIST|FULL|spread|F2|logloss|band75_90|gid | 20 | 0.39719 | [0.14835,0.64287] | 0.0040 | 0.0750 |
| HIST|T2735U_CREATIVE|spread|F2|brier|band75_90|gid | 20 | 0.11963 | [0.04463,0.17804] | 0.0040 | 0.0750 |
| HIST|FULL_CREATIVE|spread|F2|logloss|band75_90|gid | 20 | 0.48611 | [0.15329,0.71650] | 0.0030 | 0.0750 |
| HIST|LOC|spread|F1|brier|all_alt|date | 7478 | 0.01375 | [0.00391,0.02363] | 0.0050 | 0.0882 |
| HIST|FULL|total|F1|brier|band75_90|gid | 1088 | 0.00908 | [0.00284,0.01531] | 0.0060 | 0.0947 |
| HIST|FULL_CREATIVE|spread|F2|brier|band75_90|gid | 20 | 0.12000 | [0.03620,0.17106] | 0.0060 | 0.0947 |
| HIST|LOC|spread|F1|logloss|all_alt|date | 7478 | 0.04208 | [0.01307,0.06967] | 0.0070 | 0.1000 |
| HIST|FULL|spread|F1|brier|all_alt|date | 7478 | 0.01454 | [0.00388,0.02429] | 0.0070 | 0.1000 |

## 4. F3 Dec-2026 Real Kalshi Asks (full coverage gate, ET slate_date)
- F3 full coverage gate=True: quote_time_log 2,948,350 rows / 65,198 legs / 23 ET dates (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl 30,799 rows / 22 dates.
- KXNFL mapping: tickers scanned=1383, game-keys 31 (unmapped=2, mapped to 2026=29, scored=28), dropped unsettled/no-outcome rows=46, alt legs=1209, ET dates=7 (2026-12-03..2026-12-21).
- KXNFL series rows after filters: {'KXNFLSPREAD': {'rows': 717, 'alt': 700}, 'KXNFLTOTAL': {'rows': 532, 'alt': 509}}.
- F3 scoring tests vs B1_market_close (alt rungs, real ask bands):
| id | n | delta | CI | p | q_BH |
|---|---|---|---|---|---|
| F3SCORE|FULL|total|logloss|ya75_90|gid | 70 | 0.03838 | [-0.01524,0.08992] | 0.1639 | 0.5464 |
| F3SCORE|FULL|total|brier|ya75_90|gid | 70 | 0.00898 | [-0.00537,0.02157] | 0.1759 | 0.5710 |
| F3SCORE|FULL|spread|logloss|all_alt|date | 700 | 0.03224 | [-0.01717,0.12162] | 0.1829 | 0.5776 |
| F3SCORE|FULL|spread|logloss|all_alt|gid | 700 | 0.03224 | [-0.02351,0.08992] | 0.2699 | 0.7294 |
| F3SCORE|FULL_CREATIVE|total|brier|all_alt|date | 509 | -0.00472 | [-0.01115,0.01105] | 0.3068 | 0.7484 |
| F3SCORE|FULL_CREATIVE|total|logloss|all_alt|date | 509 | -0.01338 | [-0.03290,0.02226] | 0.2979 | 0.7484 |
| F3SCORE|FULL|spread|logloss|ya75_90|gid | 20 | 0.11782 | [-0.11350,0.37789] | 0.3598 | 0.7719 |
| F3SCORE|T2735U_CREATIVE|total|brier|all_alt|date | 509 | -0.00356 | [-0.01023,0.00647] | 0.3708 | 0.7719 |
| F3SCORE|T2735U_CREATIVE|total|logloss|all_alt|date | 509 | -0.01197 | [-0.03513,0.01632] | 0.3438 | 0.7719 |
| F3SCORE|T2735U_CREATIVE|spread|brier|ya35_70|gid | 212 | -0.01138 | [-0.03862,0.01868] | 0.4438 | 0.8136 |
| F3SCORE|T2735U_CREATIVE|spread|brier|ya75_90|gid | 20 | -0.03779 | [-0.09989,0.04627] | 0.4368 | 0.8136 |
| F3SCORE|FULL_CREATIVE|spread|brier|ya75_90|gid | 20 | -0.03379 | [-0.09600,0.04617] | 0.4388 | 0.8136 |
| F3SCORE|FULL_CREATIVE|spread|brier|ya35_70|gid | 212 | -0.01014 | [-0.03606,0.01761] | 0.4578 | 0.8237 |
| F3SCORE|FULL|total|logloss|all_alt|gid | 509 | 0.01095 | [-0.03476,0.04975] | 0.5857 | 0.8439 |
| F3SCORE|FULL|spread|brier|all_alt|date | 700 | 0.00325 | [-0.00820,0.03187] | 0.5627 | 0.8439 |

### F3 real-ask taker ROI arms (exact ceil 0.07 fee; alt rungs; spread<=0.05)
| arm | n | games | dates | avg_price | hit_rate | roi_post_fee |
|---|---|---|---|---|---|---|
| FULL_CREATIVE|ALL_ALT|35_70|edge | 317 | 28 | 7 | 0.521 | 0.517 | -4.42% |
| FULL_CREATIVE|ALL_ALT|35_70|no | 419 | 28 | 7 | 0.539 | 0.477 | -14.59% |
| FULL_CREATIVE|ALL_ALT|35_70|yes | 401 | 28 | 7 | 0.507 | 0.561 | 6.50% |
| FULL_CREATIVE|ALL_ALT|75_90|edge | 102 | 25 | 7 | 0.827 | 0.882 | 4.86% |
| FULL_CREATIVE|ALL_ALT|75_90|no | 321 | 28 | 7 | 0.830 | 0.810 | -4.05% |
| FULL_CREATIVE|ALL_ALT|75_90|yes | 90 | 28 | 7 | 0.825 | 0.811 | -3.39% |
| FULL_CREATIVE|spread|35_70|edge | 204 | 28 | 7 | 0.525 | 0.510 | -6.53% |
| FULL_CREATIVE|spread|35_70|no | 225 | 28 | 7 | 0.551 | 0.547 | -4.21% |
| FULL_CREATIVE|spread|35_70|yes | 212 | 28 | 7 | 0.498 | 0.514 | -0.78% |
| FULL_CREATIVE|spread|75_90|edge | 66 | 21 | 7 | 0.822 | 0.894 | 6.85% |
| FULL_CREATIVE|spread|75_90|no | 236 | 28 | 7 | 0.830 | 0.818 | -3.15% |
| FULL_CREATIVE|spread|75_90|yes | 20 | 7 | 4 | 0.808 | 0.750 | -9.09% |
| FULL_CREATIVE|total|35_70|edge | 113 | 24 | 6 | 0.514 | 0.531 | -0.55% |
| FULL_CREATIVE|total|35_70|no | 194 | 28 | 7 | 0.525 | 0.397 | -27.19% |
| FULL_CREATIVE|total|35_70|yes | 189 | 28 | 7 | 0.517 | 0.614 | 14.39% |
| FULL_CREATIVE|total|75_90|edge | 36 | 15 | 5 | 0.836 | 0.861 | 1.27% |
| FULL_CREATIVE|total|75_90|no | 85 | 28 | 7 | 0.829 | 0.788 | -6.54% |
| FULL_CREATIVE|total|75_90|yes | 70 | 28 | 7 | 0.829 | 0.829 | -1.79% |
| FULL|ALL_ALT|35_70|edge | 306 | 28 | 7 | 0.518 | 0.467 | -13.20% |
| FULL|ALL_ALT|35_70|no | 419 | 28 | 7 | 0.539 | 0.477 | -14.59% |
| FULL|ALL_ALT|35_70|yes | 401 | 28 | 7 | 0.507 | 0.561 | 6.50% |
| FULL|ALL_ALT|75_90|edge | 112 | 25 | 6 | 0.825 | 0.786 | -6.41% |
| FULL|ALL_ALT|75_90|no | 321 | 28 | 7 | 0.830 | 0.810 | -4.05% |
| FULL|ALL_ALT|75_90|yes | 90 | 28 | 7 | 0.825 | 0.811 | -3.39% |
| FULL|spread|35_70|edge | 195 | 28 | 7 | 0.521 | 0.503 | -7.03% |
| FULL|spread|35_70|no | 225 | 28 | 7 | 0.551 | 0.547 | -4.21% |
| FULL|spread|35_70|yes | 212 | 28 | 7 | 0.498 | 0.514 | -0.78% |
| FULL|spread|75_90|edge | 68 | 20 | 6 | 0.822 | 0.912 | 8.87% |
| FULL|spread|75_90|no | 236 | 28 | 7 | 0.830 | 0.818 | -3.15% |
| FULL|spread|75_90|yes | 20 | 7 | 4 | 0.808 | 0.750 | -9.09% |
| FULL|total|35_70|edge | 111 | 24 | 7 | 0.515 | 0.405 | -24.17% |
| FULL|total|35_70|no | 194 | 28 | 7 | 0.525 | 0.397 | -27.19% |
| FULL|total|35_70|yes | 189 | 28 | 7 | 0.517 | 0.614 | 14.39% |
| FULL|total|75_90|edge | 44 | 17 | 4 | 0.829 | 0.591 | -29.88% |
| FULL|total|75_90|no | 85 | 28 | 7 | 0.829 | 0.788 | -6.54% |
| FULL|total|75_90|yes | 70 | 28 | 7 | 0.829 | 0.829 | -1.79% |
- F3 ROI both-cluster pass=False (both=0, gid-only=0); roots=[].

## 5. Maker Fill-Conditional Simulation & Multiplicity
- maker_fill_simulator.py on `fbq404_work/shadow_sim.parquet`: score_rows=9989, matched_trades=0, matched_arms=0, maker_tests=0.
- shadow_sim dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'], series=['KXNBA3PT', 'KXNBAAST', 'KXNBAPTS', 'KXNBAREB', 'KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNHLPTS']. maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; B=2000 gid/date bootstrap; maker fee 0.0175 ceil. shadow_sim cache holds NCAAB totals/spreads and NBA/NHL props only; KXNFLSPREAD/KXNFLTOTAL have zero overlap, so no maker ROI or |Delta_AS| claim is made.
- |Delta_AS| reduction pass=False (n=0).
- Multiplicity: Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored; total tests=300, with p=300, BH<=0.05=0, Holm<=0.05=0, family BH<=0.05=21.

## 6. Frozen Evaluator / Blind Recompute & Guardrails
- Frozen evaluator variant: F3_NFL_KEYNUMBER_FULL_alt_all; metrics={"n": 1209, "brier": 0.22571914, "brier_model": 0.22571914, "brier_market": 0.16869512, "brier_skill_vs_market": -0.33803003, "log_loss": 0.67945514, "ece_10bin": 0.10704737, "roi_pre_fee": 0.05415436, "roi_post_fee": 0.00558835, "hit_rate": 0.40033085, "p_value_roi_post_fee_le0": 0.47426287}
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 1209, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-21)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 1209, "claimed": 1209.0, "units": "count", "recomputed": 1209, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.22571914, "claimed": 0.22571914, "units": "fraction", "recomputed": 0.22571914, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.67945514, "claimed": 0.67945514, "units": "fraction
- Real-vig audit: fs_parlay_legs has only NFL player-prop rows (no game total/spread rows; translated_main_fair game-line rows=0). F1/F2 gate uses real closing lines from data/raw/nfl_games.csv; F3 ROI uses real Kalshi asks only. Banned translated_main_fair / zero-vig synthetic rows are never used for ROI or EDGE claims. (translated_main_fair game-line rows=0).
- ET slate_date UTC->America/New_York joins; Nov 28-29 excluded; full multi-date Dec-2026 quote_time_log + results.jsonl coverage gate; zero SQLite writes; read-only derived inputs; no live wiring/bets/API/secrets/git push; temp prediction dumps deleted.

## 7. Verdict & Why
- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).
- **No variant beat B1_market_close OOS on F1 & F2 Brier/logloss with clustered CI and BH q<=0.05, and no F3 real-ask alt-rung taker/maker arm passed the both-cluster positive net-of-fee ROI gate. Weather/pace/key-number adjustments do not clear the multiple-testing threshold against the strong closing-line discrete PMF baseline.**

## 8. Artifacts
- Script: `fbq490_nfl_alt_spread_total_key_number_weather_pmf.py`; Metrics: `fbq490_nfl_alt_spread_total_key_number_weather_pmf.json`; Report: `fbq490_nfl_alt_spread_total_key_number_weather_pmf.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
