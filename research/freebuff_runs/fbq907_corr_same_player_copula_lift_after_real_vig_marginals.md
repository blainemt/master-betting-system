# FBQ-907 — Separate marginal skill from dependence: copula lift over real-vig implied marginals by archetype

## Verdict

**NO EDGE.** EDGE=False; DEPLOYABLE_FIX=False.
- **Confidence:** moderate-high on the dependence-vs-independence calibration result in historical real-vig panels; high that no EDGE can be claimed (no 2-leg combo ask, F3 test ET dates 12<15); low on monetization without real same-player RFQ fills.
- **Strongest counterargument first:** Strongest counterargument: same-player dependence is already known and priced in SGP/RFQ, and there is no executable 2-leg same-player combo ask in F3 (zero standalone 2-leg fills), so a descriptive copula lift cannot be monetized; moreover the fitted copula over-predicts the observed joint hit rate (pred ~0.297 vs obs ~0.267 on F1) because the positive dependence signal is partly already embedded in the de-vigged consensus marginals, and the relative lift (~22% of marginal product) sits between the FBQ-864 7% tax and the FBQ-849 same-player-present 28.6% markup, so it does not clear the same-player RFQ haircut. The OOS log-loss improvement over independence is real but small (~0.0015-0.0021).

## What was tested
- Same-player cross-stat pairs: PTS+REB, PTS+AST, PTS+3PM, REB+AST, REB+3PM, AST+3PM.
- Marginals fixed to de-vigged consensus_main probabilities from `data/odds_hist.db` (>=2 books, proportional devig, ET date) for historical seasons; real Kalshi mid for Dec-2026 F3.
- Copulas fitted per archetype x pair on train seasons only (Gaussian, Student-t, Clayton; primary selected by training log-likelihood among these three; Gumbel descriptive). Empirical rank copula benchmark fitted on the same train box.
- Walk-forward splits: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26. F3 train 2026-12-03..2026-12-10 -> test 2026-12-11..latest settled ET date; zero train/test game overlap; Nov 28-29 excluded.
- Primary endpoints: OOS joint log-loss/Brier of copula joint vs independent marginal product (dependence null, not an SGP baseline) and vs empirical copula joint; realized dependence lift = observed joint minus marginal product; all with game- and ET-date-clustered bootstrap CIs; BH and Holm across every cell.
- Every cell compared to a price-matched placebo (shuffle leg-2 outcome within marginal-product deciles).

## Data coverage and guardrails
- Box history: 89,048 rows; seasons {'2023-24': 26309, '2024-25': 26231, '2025-26': 26565, '2026-27': 9943}; archetype counts {'high_usage_big': 4650, 'inside_big': 4007, 'playmaker_guard': 6968, 'role_other': 51004, 'scoring_wing': 11044, 'three_pt_specialist': 7166}.
- odds_hist.db (read-only `?mode=ro`): raw rows=480392, 2+ book consensus rows=87205, matched box rows=84073, players=539; historical pair rows=149,547.
- F3 full coverage: quote_time_log pregame tickers=76434, ET dates=27; matched settled tickers=33,736, ET dates=22; full F3 coverage gate=True. Valid NBA prop legs=16,173 over 19 ET dates.
- F3 split: train_rows=17318, test_rows=43275, train_dates=7, test_dates=12, game_overlap=0; test ET dates ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26', '2026-12-27']. F3 test ET date gate (>=15)=False.
- Guardrails: translated_main_fair rows used=0; no synthetic ask ROI; no maker ROI claim; no bets/RFQs/APIs/secrets; odds_hist opened read-only; all timestamps converted to America/New_York ET; Nov 28-29 excluded; independence used only as the dependence null, never as an SGP baseline; no nth-root smear. Parent FBQ-883 Gaussian CDF output-initialization bug fixed.

## Historical OOS results (marginals fixed to real-vig consensus_main)
| Fold | Test season | Pair rows | Games | ET dates | Obs joint | Pred indep | Pred copula | Pred empirical | LogLoss indep | LogLoss copula | LogLoss empirical | Brier indep | Brier copula | Brier empirical | Rel lift copula | Rel lift observed |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 2024-25 | 44,957 | 441 | 161 | 0.2671 | 0.2429 | 0.2970 | 0.3015 | 0.5756 | 0.5743 | 0.5780 | 0.1940 | 0.1934 | 0.1950 | 22.30% | 9.98% |
| F2 | 2025-26 | 41,465 | 437 | 160 | 0.2665 | 0.2413 | 0.2947 | 0.2999 | 0.5764 | 0.5741 | 0.5775 | 0.1941 | 0.1933 | 0.1947 | 22.14% | 10.45% |

Per-fold dependence tests (overall, game/date clustered bootstrap 95% CI; delta = copula minus independent or observed minus product; negative delta log-loss = copula better):
| Fold | Metric | Mean | Primary cluster | CI95 | p_two | n | games | dates |
|---|---|---:|---|---:|---:|---:|---:|---:|
| F1 | d_logloss_cop_ind | -0.00134 | game | [-0.00382, 0.00117] | 0.3217 | 44,957 | 441 | 161 |
| F1 | realized_dependence_pp | 2.42485 | game | [1.73263, 3.23838] | 0.0025 | 44,957 | 441 | 161 |
| F2 | d_logloss_cop_ind | -0.00230 | date | [-0.00518, 0.00034] | 0.0823 | 41,465 | 437 | 160 |
| F2 | realized_dependence_pp | 2.52190 | date | [1.68313, 3.39979] | 0.0025 | 41,465 | 437 | 160 |

Per-cell details (6-archetype and broad guard/wing/big groups are in the metrics JSON; representative cells below):
| Fold | Group | Pair | n | Obs joint | Pred indep | Pred copula | Pred emp | LogLoss indep | LogLoss copula | dLL cop-ind | dLL CI95 | Rel lift | Haircut flags | Placebo p (dLL/dep) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|
| F1 | role_other | pts+reb | 3939 | 0.268 | 0.246 | 0.343 | 0.340 | 0.5793 | 0.5911 | 0.01185 | [0.0028, 0.0202] | 39.30% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct,fbq849_same_player_present_markup_pct | 0.008/0.008 |
| F1 | role_other | pts+tpm | 3300 | 0.354 | 0.237 | 0.346 | 0.372 | 0.6766 | 0.6412 | -0.03539 | [-0.0452, -0.0244] | 46.16% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct,fbq849_same_player_present_markup_pct | 0.008/0.008 |
| F1 | role_other | pts+ast | 2942 | 0.245 | 0.246 | 0.322 | 0.317 | 0.5531 | 0.5675 | 0.01438 | [0.0072, 0.0206] | 30.82% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct,fbq849_same_player_present_markup_pct | 0.008/0.008 |
| F1 | role_other | reb+tpm | 2755 | 0.221 | 0.233 | 0.274 | 0.287 | 0.5161 | 0.5232 | 0.00713 | [0.0035, 0.0108] | 17.36% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct | 0.025/0.017 |
| F1 | role_other | reb+ast | 2461 | 0.240 | 0.244 | 0.306 | 0.302 | 0.5466 | 0.5574 | 0.01079 | [0.0053, 0.0164] | 25.45% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct | 0.008/0.008 |
| F1 | role_other | ast+tpm | 2108 | 0.232 | 0.234 | 0.285 | 0.297 | 0.5299 | 0.5371 | 0.00719 | [0.0026, 0.0121] | 21.46% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct | 0.008/0.017 |
| F1 | scoring_wing | pts+reb | 2004 | 0.264 | 0.246 | 0.286 | 0.295 | 0.5753 | 0.5757 | 0.00040 | [-0.0052, 0.0056] | 16.09% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct | 0.008/0.008 |
| F1 | scoring_wing | pts+tpm | 1924 | 0.340 | 0.246 | 0.321 | 0.328 | 0.6549 | 0.6336 | -0.02123 | [-0.0329, -0.0093] | 30.48% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct,fbq849_same_player_present_markup_pct | 0.008/0.008 |
| F1 | scoring_wing | pts+ast | 1886 | 0.240 | 0.248 | 0.292 | 0.288 | 0.5483 | 0.5550 | 0.00671 | [0.0011, 0.0126] | 17.82% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct | 0.388/0.388 |
| F1 | scoring_wing | reb+tpm | 1406 | 0.241 | 0.243 | 0.246 | 0.246 | 0.5435 | 0.5436 | 0.00006 | [-0.0003, 0.0004] | 1.10% | - | 0.008/0.008 |
| F1 | scoring_wing | reb+ast | 1389 | 0.253 | 0.246 | 0.267 | 0.261 | 0.5623 | 0.5626 | 0.00029 | [-0.0028, 0.0035] | 8.57% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct | 0.025/0.033 |
| F1 | scoring_wing | ast+tpm | 1327 | 0.237 | 0.244 | 0.258 | 0.251 | 0.5404 | 0.5414 | 0.00099 | [-0.0010, 0.0028] | 5.36% | fbq853_mean_leg_markup_2leg_pct | 0.083/0.058 |
| F2 | role_other | pts+reb | 3575 | 0.267 | 0.244 | 0.339 | 0.338 | 0.5804 | 0.5910 | 0.01067 | [0.0011, 0.0203] | 38.71% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct,fbq849_same_player_present_markup_pct | 0.008/0.008 |
| F2 | role_other | pts+tpm | 2883 | 0.341 | 0.239 | 0.349 | 0.376 | 0.6645 | 0.6373 | -0.02714 | [-0.0384, -0.0163] | 46.36% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct,fbq849_same_player_present_markup_pct | 0.008/0.008 |
| F2 | role_other | pts+ast | 2468 | 0.241 | 0.244 | 0.322 | 0.320 | 0.5477 | 0.5638 | 0.01606 | [0.0072, 0.0250] | 32.02% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct,fbq849_same_player_present_markup_pct | 0.008/0.008 |
| F2 | role_other | reb+tpm | 2327 | 0.220 | 0.234 | 0.273 | 0.296 | 0.5221 | 0.5288 | 0.00677 | [0.0023, 0.0113] | 16.56% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct | 0.017/0.017 |
| F2 | role_other | reb+ast | 2039 | 0.246 | 0.240 | 0.302 | 0.307 | 0.5531 | 0.5609 | 0.00777 | [0.0015, 0.0147] | 26.04% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct | 0.008/0.008 |
| F2 | scoring_wing | pts+reb | 1984 | 0.255 | 0.245 | 0.282 | 0.292 | 0.5635 | 0.5652 | 0.00166 | [-0.0035, 0.0061] | 15.36% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct | 0.008/0.008 |
| F2 | scoring_wing | pts+tpm | 1911 | 0.352 | 0.242 | 0.347 | 0.336 | 0.6743 | 0.6435 | -0.03077 | [-0.0440, -0.0163] | 43.33% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct,fbq849_same_player_present_markup_pct | 0.008/0.008 |
| F2 | scoring_wing | pts+ast | 1871 | 0.250 | 0.245 | 0.281 | 0.286 | 0.5610 | 0.5634 | 0.00245 | [-0.0030, 0.0068] | 14.73% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct | 0.017/0.017 |
| F2 | role_other | ast+tpm | 1705 | 0.228 | 0.235 | 0.286 | 0.307 | 0.5290 | 0.5377 | 0.00870 | [0.0021, 0.0155] | 21.80% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct,fbq849_any_same_player_markup_pct | 0.017/0.017 |
| F2 | scoring_wing | reb+tpm | 1541 | 0.236 | 0.238 | 0.240 | 0.242 | 0.5391 | 0.5391 | 0.00003 | [-0.0002, 0.0002] | 0.69% | - | 0.281/0.298 |
| F2 | scoring_wing | reb+ast | 1528 | 0.244 | 0.241 | 0.264 | 0.261 | 0.5469 | 0.5479 | 0.00110 | [-0.0019, 0.0040] | 9.48% | fbq853_mean_leg_markup_2leg_pct,fbq864_mean_tax_pct | 0.008/0.008 |
| F2 | scoring_wing | ast+tpm | 1481 | 0.226 | 0.239 | 0.252 | 0.247 | 0.5279 | 0.5293 | 0.00139 | [-0.0004, 0.0029] | 5.59% | fbq853_mean_leg_markup_2leg_pct | 0.306/0.314 |

## RFQ haircut comparison
- Benchmarks (relative to leg ask product): FBQ-853 mean 2-leg markup 2.36%; FBQ-864 mean tax 7.05%; FBQ-849 any same-player pair markup_agg 9.8%; FBQ-849 same-player-present markup_agg 28.6%.
- Historical copula relative lift: F1 22.30%, F2 22.14%; observed relative lift F1 9.98%, F2 10.45%.
- Flags per cell are in the metrics JSON (`haircut_flags`); cells clear the FBQ-853/FBQ-864 benchmarks but not the FBQ-849 same-player-present 28.6% markup, so lift is not shown to exceed the same-player RFQ haircut. No ROI claim is made (no executable 2-leg ask).

## Dec-2026 Kalshi F3 (marginals = real Kalshi mid; no combo ask)
- Test rows=43,275; games=96; dates=12; obs joint=0.1821; pred indep=0.1679; pred copula=0.1826; pred empirical=0.1767; LogLoss indep=0.3311; copula=0.3367; empirical=0.3908; Brier indep=0.0992; copula=0.0988; empirical=0.1001.
- Copula-minus-independent delta log-loss=0.00557 (CI95 [0.00176, 0.00984], p=0.0075).
- No ROI or EDGE claim: no 2-leg same-player combo ask exists in F3; ask product is a diagnostic reference only, not an SGP price or nth-root fair value. F3 test ET dates < 15, so the EDGE date gate fails.

## Feature discovery (new candidate variables, strict WF OOS)
- New candidates tested: ['rest_days_player', 'starter_rate10', 'min_trend3_10', 'pts_vol10'] — definitions: {'rest_days_player': "days since player's previous game (schedule/fatigue, strictly prior)", 'starter_rate10': 'player prior-10-game starter fraction (role/rotation stability)', 'min_trend3_10': 'player recent-3-game mean minutes minus prior-10-game mean minutes (rotation trend)', 'pts_vol10': 'player prior-10-game scoring coefficient of variation pts_sd10/pts_m10 (hidden luck/volatility)'}
| Fold | Feature | n_train | n_test | Coef z | Brier base | Brier aug | Delta Brier | CI95 | p | q_BH | q_Holm |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| F1 | rest_days_player | 63,125 | 44,957 | -0.0135 | 0.19209 | 0.19251 | 0.000415 | [0.00004, 0.00104] | 0.0224 | 0.06167954197635495 | 1.0 |
| F1 | starter_rate10 | 63,125 | 44,957 | -0.0067 | 0.19209 | 0.19212 | 0.000024 | [-0.00000, 0.00005] | 0.0723 | 0.17185366393740809 | 1.0 |
| F1 | min_trend3_10 | 63,125 | 44,957 | -0.0265 | 0.19209 | 0.19207 | -0.000028 | [-0.00011, 0.00005] | 0.5761 | 0.7485448229138137 | 1.0 |
| F1 | pts_vol10 | 63,125 | 44,957 | -0.0278 | 0.19209 | 0.19205 | -0.000049 | [-0.00013, 0.00004] | 0.2569 | 0.44553739109017576 | 1.0 |
| F2 | rest_days_player | 108,082 | 41,465 | -0.0044 | 0.19214 | 0.19213 | -0.000009 | [-0.00004, 0.00001] | 0.5611 | 0.7384933450916036 | 1.0 |
| F2 | starter_rate10 | 108,082 | 41,465 | 0.0128 | 0.19214 | 0.19209 | -0.000047 | [-0.00009, -0.00000] | 0.0374 | 0.09892914771893795 | 1.0 |
| F2 | min_trend3_10 | 108,082 | 41,465 | -0.0268 | 0.19214 | 0.19211 | -0.000031 | [-0.00012, 0.00007] | 0.5511 | 0.7304968710299722 | 1.0 |
| F2 | pts_vol10 | 108,082 | 41,465 | -0.0316 | 0.19214 | 0.19203 | -0.000107 | [-0.00020, -0.00002] | 0.0075 | 0.024094491564784312 | 1.0 |

## Multiplicity and gates
- Ledger tests=1124; BH q<=0.05=365; Holm=0; families={'dependence_logloss': 180, 'dependence_brier': 180, 'copula_vs_empirical_ll': 180, 'copula_vs_empirical_brier': 180, 'dependence_lift_pp': 180, 'realized_dependence_pp': 180, 'overall_d_ll_cop_ind': 6, 'overall_d_brier_cop_ind': 6, 'overall_d_ll_cop_emp': 6, 'overall_d_brier_cop_emp': 6, 'overall_lift_cop_pp': 6, 'overall_dep_obs_pp': 6, 'feature_discovery': 8}.
- Gates: EDGE=False (no executable 2-leg combo ask; F3 test ET dates 12; no ROI proof); DEPLOYABLE_FIX=False; calibration_win=False; F3 full coverage=True; historical copula beats independent log-loss/Brier both folds=True/True; beats empirical copula both folds=True; F3 beats independent log-loss/Brier=False/True; Holm-significant dependence tests=0.
- Gate status: NO EDGE: dependence lift exists descriptively but copula calibration improvement is not robust/significant enough after multiplicity, or exceeds no executable RFQ haircut; no 2-leg ask/ROI proof; F3 test ET dates < 15.

## Verdict rationale and next branches
- Exact reason it missed: the same-player dependence lift is real descriptively (observed joint exceeds marginal product by ~2.4pp overall) and the copula improves log-loss only marginally, but the improvement does not robustly clear the multiplicity gate across folds/F3 or the same-player RFQ haircut, and there is no executable 2-leg combo ask to monetize it; F3 test ET dates < 15.
- Next branches: (1) forward-log standalone 2-leg same-player RFQ fills over >=15 ET dates to price dependence directly vs the fitted copula; (2) test conditional (role/minutes/injury) copulas and lineup-context dependence on the same real-vig marginals with price-matched placebos.

## Artifacts
- Script: `fbq907_corr_same_player_copula_lift_after_real_vig_marginals.py`
- Metrics: `fbq907_corr_same_player_copula_lift_after_real_vig_marginals.json`
- Report: `fbq907_corr_same_player_copula_lift_after_real_vig_marginals.md`
- OOS prediction CSV not written: verdict is neither EDGE nor DEPLOYABLE FIX-with-ROI; no intermediate prediction dumps kept.
